"""Persistent workstation queue for explicitly submitted migration reviews."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import time
from uuid import uuid4

from .scanner import inventory
from .verification import validate_revision
from .workflow import compare_revisions, migration_review


def open_queue(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        create table if not exists jobs (
            id text primary key,
            submitted_at text not null default current_timestamp,
            finished_at text,
            state text not null default 'queued'
                check(state in ('queued', 'running', 'passed', 'failed', 'error')),
            request text not null,
            result text,
            error text
        )
    """)
    return connection


def submit(queue: Path, baseline: Path, candidate: Path, image: str, question: str) -> dict:
    baseline = validate_revision(baseline, image)
    candidate = validate_revision(candidate, image)
    if len(question) > 1500:
        raise ValueError("Question must be at most 1500 characters.")
    job_id = uuid4().hex
    request = {"baseline": str(baseline), "candidate": str(candidate), "image": image,
               "question": question}
    with closing(open_queue(queue)) as connection, connection:
        connection.execute("insert into jobs(id,request) values (?,?)", (job_id, json.dumps(request)))
    return {"id": job_id, "state": "queued"}


def job_status(queue: Path, job_id: str) -> dict:
    with closing(open_queue(queue)) as connection:
        row = connection.execute("""
            select id, submitted_at, finished_at, state, result, error from jobs where id = ?
        """, (job_id,)).fetchone()
    if row is None:
        raise ValueError("Job ID was not found.")
    status = dict(row)
    if status["result"] is not None:
        status["result"] = json.loads(status["result"])
    return status


def run_next(queue: Path) -> str | None:
    with closing(open_queue(queue)) as connection, connection:
        connection.execute("begin immediate")
        row = connection.execute("""
            update jobs set state = 'running' where id = (
                select id from jobs where state = 'queued' order by rowid limit 1
            ) returning id, request
        """).fetchone()
    if row is None:
        return None

    result = None
    error = None
    state = "error"
    try:
        request = json.loads(row["request"])
        baseline = Path(request["baseline"])
        candidate = Path(request["candidate"])
        result = migration_review(inventory(candidate), request["question"])
        state = compare_revisions(result, baseline, candidate, request["image"])
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        error = str(exc)
    finally:
        if result and state == "error":
            result["stages"][-1]["status"] = state
        with closing(open_queue(queue)) as connection, connection:
            connection.execute("""
                update jobs set state = ?, result = ?, error = ?, finished_at = current_timestamp
                where id = ?
            """, (state, json.dumps(result) if result is not None else None,
                  error or ("Worker interrupted or verification failed." if state == "error" else None),
                  row["id"]))
    return row["id"]


def work(queue: Path, watch: bool) -> None:
    while True:
        job_id = run_next(queue)
        if job_id:
            status = job_status(queue, job_id)
            print(json.dumps({"id": job_id, "state": status["state"]}), flush=True)
        if not watch:
            return
        if job_id is None:
            time.sleep(2)
