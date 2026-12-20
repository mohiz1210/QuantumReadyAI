"""Local workstation API for the React app. Do not expose this service publicly."""

from contextlib import asynccontextmanager
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import cloud
from .config import load_config
from .knowledge import load_corpus
from .presentation import validate_report
from .rag import answer, database_corpus
from .scanner import inventory
from .assessment import assess
from .workflow import migration_review
from .github_archive import ArchiveError, scan_public_repository
from .migration_patch import MARKER, draft_patch

PROJECT = Path(__file__).resolve().parents[2]
ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"}
HOSTED = os.environ.get("QR_MODE") == "hosted"
HOSTED_SEMANTIC = os.environ.get("QR_HOSTED_SEMANTIC") == "1"
if HOSTED:
    ORIGINS = {value for origin in os.environ.get("QR_FRONTEND_ORIGINS", "").split(",")
               if (value := origin.strip().removesuffix("/"))}
    api_hosts = [host.strip() for host in os.environ.get("QR_API_HOSTS", "").split(",") if host.strip()]
    render_hostname = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_hostname:
        api_hosts.append(render_hostname)
    if not ORIGINS or not api_hosts or any("*" in host for host in api_hosts):
        raise RuntimeError("Hosted mode requires QR_FRONTEND_ORIGINS and exact QR_API_HOSTS.")
else:
    api_hosts = ["127.0.0.1", "localhost"]


@asynccontextmanager
async def lifespan(app):
    if not HOSTED:
        load_config(PROJECT / ".env")
    yield


app = FastAPI(title="QuantumReady API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=sorted(ORIGINS),
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization", "X-QuantumReady-Client"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=api_hosts)


@app.middleware("http")
async def local_request_guard(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in ORIGINS:
        return JSONResponse({"detail": "Origin not allowed."}, status_code=403)
    if request.method == "POST":
        if request.headers.get("x-quantumready-client") != "1":
            return JSONResponse({"detail": "Missing application request header."}, status_code=403)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "JSON content required."}, status_code=415)
        # Limit streamed bodies too, without relying on a caller-provided length.
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 5_000_000:
                return JSONResponse({"detail": "Request exceeds the 5 MB limit."}, status_code=413)
        request._body = bytes(body)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, error):
    return JSONResponse({"detail": "Invalid request fields. Check the form and try again."}, status_code=422)


@app.exception_handler(Exception)
async def service_error(request, error):
    return JSONResponse({"detail": "Operation failed. Check service configuration and connectivity."}, status_code=502)


class ScanRequest(BaseModel):
    path: str = Field(default="", max_length=4096)
    example: Literal["basic", "mixed"] | None = None
    github_url: str | None = Field(default=None, max_length=500)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1500)
    generate: bool = False


class AssessmentRequest(BaseModel):
    report: dict


class ReviewRequest(AssessmentRequest):
    question: str = Field(default="", max_length=1500)
    semantic: bool = False


class PatchRequest(BaseModel):
    target: str = Field(min_length=1, max_length=240)


class SaveRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    report: dict
    consent: bool = False


def scan_root() -> Path:
    return Path(os.environ.get("QR_SCAN_ROOT", str(PROJECT))).resolve()


def user_connection(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in to access saved reports.")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "Sign in to access saved reports.")
    try:
        connection = cloud.client()
        user = connection.auth.get_user(token)
        if not user.user:
            raise ValueError("Missing user")
        # New request-scoped client; never share another user's bearer token.
        connection.postgrest.auth(token)
        return connection
    except Exception:
        raise HTTPException(401, "Session could not be verified. Sign in again.") from None


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "hosted" if HOSTED else "local"}


@app.get("/api/config")
def public_config():
    corpus = load_corpus()
    return {"supabase_url": os.environ.get("SUPABASE_URL", ""),
            "supabase_publishable_key": os.environ.get("SUPABASE_PUBLISHABLE_KEY", ""),
            "scan_root": "" if HOSTED else str(scan_root()), "corpus_version": corpus["version"],
            "workspace_scans_enabled": not HOSTED,
            "hosted_github_scans": HOSTED,
            "sources_count": len(corpus["sources"]),
            "generation_configured": not HOSTED and bool(os.environ.get("HF_TOKEN"))}


@app.post("/api/scan")
def scan(request: ScanRequest, authorization: str | None = Header(default=None)):
    if HOSTED and request.path:
        raise HTTPException(403, "Local folder scanning is available in the workstation app.")
    if HOSTED and request.github_url and not request.example:
        if not authorization:
            raise HTTPException(401, "Sign in to scan a public GitHub repository.")
        user_connection(authorization)
        try:
            return scan_public_repository(request.github_url)
        except ArchiveError as error:
            raise HTTPException(error.status, str(error)) from None
    if request.example:
        path = PROJECT / "examples" / ("demo_repository" if request.example == "basic" else "sample_crypto_project")
    elif request.github_url:
        path = clone_github_repository(request.github_url)
        try:
            return {"name": path.name, "report": cloud.prepare_report(inventory(path))}
        finally:
            shutil.rmtree(path.parent, ignore_errors=True)
    else:
        if not request.path.strip():
            raise HTTPException(422, "Choose a repository folder or a bundled example.")
        path = Path(request.path).resolve()
        if not path.is_relative_to(scan_root()):
            raise HTTPException(403, "Folder is outside the configured scan workspace.")
    if not path.is_dir():
        raise HTTPException(404, "Repository folder does not exist.")
    return {"name": path.name, "report": cloud.prepare_report(inventory(path))}


def clone_github_repository(url: str) -> Path:
    """Clone a public GitHub repository without credentials or submodules."""
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100})(?:\.git)?/?", url.strip())
    if not match:
        raise HTTPException(422, "Enter a public https://github.com/owner/repository URL.")
    owner, repository = match.groups()
    repository = repository.removesuffix(".git")
    if repository in {"", ".", ".."}:
        raise HTTPException(422, "Invalid GitHub repository URL.")
    temp_root = Path(tempfile.mkdtemp(prefix="quantumready-github-"))
    target = temp_root / "repository"
    command = ["git", "-c", "credential.helper=", "-c", "protocol.file.allow=never",
               "clone", "--depth", "1", "--single-branch", "--no-recurse-submodules",
               "--", f"https://github.com/{owner}/{repository}.git", str(target)]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=90,
                                   check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if completed.returncode:
            shutil.rmtree(temp_root, ignore_errors=True)
            raise HTTPException(422, "Could not clone that public repository. Check its URL and try again.")
        return target
    except subprocess.TimeoutExpired:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise HTTPException(408, "Repository clone timed out. Try a smaller repository.") from None


@app.post("/api/ask")
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(422, "Enter a question.")
    if HOSTED and request.generate:
        raise HTTPException(403, "Hosted mode supports source retrieval. Use the workstation app for model generation.")
    return answer(request.question, use_model=request.generate)


@app.post("/api/assess")
def assessment(request: AssessmentRequest):
    try:
        validate_report(request.report)
    except ValueError:
        raise HTTPException(422, "Invalid scan report.") from None
    return assess(request.report)


@app.post("/api/migration-review")
def review(request: ReviewRequest):
    try:
        validate_report(request.report)
    except ValueError:
        raise HTTPException(422, "Invalid scan report.") from None
    semantic_allowed = not HOSTED or HOSTED_SEMANTIC
    result = migration_review(request.report, request.question, database_corpus(),
                              semantic=request.semantic and semantic_allowed)
    if not semantic_allowed and request.semantic and result["retrieval"]:
        result["retrieval"]["retrieval_notice"] = "Semantic search is disabled on this API. Keyword retrieval was used."
    return result


@app.post("/api/patch-draft")
def patch_draft(request: PatchRequest):
    try:
        patch = draft_patch(request.target)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    return {"patch": patch, "marker": MARKER}


@app.get("/api/sources")
def sources():
    corpus = load_corpus()
    return {"version": corpus["version"], "sources": [
        {key: value for key, value in source.items() if key != "passages"} for source in corpus["sources"]]}


@app.get("/api/scans")
def scans(connection=Depends(user_connection)):
    return cloud.list_scans(connection)


@app.get("/api/scans/{scan_id}")
def saved_scan(scan_id: UUID, connection=Depends(user_connection)):
    rows = cloud.get_scan(connection, str(scan_id))
    if not rows:
        raise HTTPException(404, "Report not found for this account.")
    try:
        validate_report(rows[0]["report"])
    except ValueError:
        raise HTTPException(422, "Stored report has an unsupported format.") from None
    return rows[0]


@app.post("/api/scans", status_code=201)
def save(request: SaveRequest, connection=Depends(user_connection)):
    if not request.consent or not request.name.strip():
        raise HTTPException(422, "A repository name and upload consent are required.")
    try:
        validate_report(request.report)
    except ValueError:
        raise HTTPException(422, "Invalid scan report.") from None
    return {"id": cloud.save_report(connection, request.name.strip(), request.report)}


# Hash-based client routing lets built assets be served without a catch-all API route.
if (PROJECT / "frontend" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=PROJECT / "frontend" / "dist", html=True), name="frontend")
