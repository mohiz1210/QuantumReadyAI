import argparse
import json
import sys
from getpass import getpass
from pathlib import Path
from uuid import UUID

from .scanner import inventory


def main() -> int:
    parser = argparse.ArgumentParser(description="QuantumReady AI cryptography inventory")
    parser.add_argument("--env-file", type=Path, default=Path(".env"),
                        help="Explicit configuration file (default: .env in current directory)")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Inventory Python cryptography API references")
    scan.add_argument("repository", type=Path)
    scan.add_argument("--output", type=Path, help="Write a JSON report to a new file")
    scan.add_argument("--upload", action="store_true", help="Upload file evidence to your Supabase account")
    scan.add_argument("--name", help="Repository label required for upload")
    scan.add_argument("--email", help="Supabase account email required for upload")
    commands.add_parser("db-check", help="Check the privileged database connection")
    migrate = commands.add_parser("db-migrate", help="Apply pending database migrations")
    migrate.add_argument("--directory", type=Path, default=Path("supabase/migrations"))
    commands.add_parser("db-seed-knowledge", help="Seed reviewed NIST/NCCoE summaries into Supabase")
    listing = commands.add_parser("scans", help="List your latest 50 saved scans")
    listing.add_argument("--email", required=True)
    show = commands.add_parser("show-scan", help="Retrieve one of your saved scan reports")
    show.add_argument("scan_id", type=UUID)
    show.add_argument("--email", required=True)
    signup = commands.add_parser("signup", help="Register a Supabase account")
    signup.add_argument("--email", required=True)
    ask = commands.add_parser("ask", help="Retrieve cited standards summaries and optionally generate an answer")
    ask.add_argument("question")
    ask.add_argument("--generate", action="store_true", help="Send question and public passages to Hugging Face")
    verify = commands.add_parser("verify-migration", help="Compare tests in reviewed baseline and candidate snapshots")
    verify.add_argument("baseline", type=Path)
    verify.add_argument("candidate", type=Path)
    verify.add_argument("--image", required=True, help="Full local Linux Python test image ID (sha256:...)")
    review = commands.add_parser("migration-review", help="Scan a candidate and prepare a cited migration review")
    review.add_argument("candidate", type=Path)
    review.add_argument("--question", default="")
    review.add_argument("--semantic", action="store_true", help="Use cached local sentence embeddings with keyword retrieval")
    commands.add_parser("prepare-embeddings", help="Download the local embedding model for Migration review")
    review.add_argument("--baseline", type=Path)
    review.add_argument("--image", help="Local test image ID for optional baseline comparison")
    patch = commands.add_parser("export-patch", help="Export a patch between reviewed Git commits")
    patch.add_argument("repository", type=Path)
    patch.add_argument("baseline")
    patch.add_argument("candidate")
    patch.add_argument("output", type=Path)
    generate_patch = commands.add_parser("generate-patch", help="Draft an ML-KEM-768 adapter patch from a marked Python stub")
    generate_patch.add_argument("repository", type=Path)
    generate_patch.add_argument("target", help="Repository-relative path of the marked Python stub")
    generate_patch.add_argument("output", type=Path)
    jobs = commands.add_parser("jobs", help="Queue and run reviewed migration comparisons locally")
    jobs.add_argument("--queue", type=Path, default=Path("reports/jobs.sqlite3"))
    job_commands = jobs.add_subparsers(dest="job_command", required=True)
    submit = job_commands.add_parser("submit", help="Queue approved baseline and candidate snapshots")
    submit.add_argument("baseline", type=Path)
    submit.add_argument("candidate", type=Path)
    submit.add_argument("--image", required=True)
    submit.add_argument("--question", default="")
    worker = job_commands.add_parser("work", help="Process the next queued job")
    worker.add_argument("--watch", action="store_true", help="Stay active and process later submissions")
    status = job_commands.add_parser("status", help="Read job status and results")
    status.add_argument("id")
    args = parser.parse_args()
    if args.command == "migration-review" and bool(args.baseline) != bool(args.image):
        parser.error("migration-review requires --baseline and --image together")
    if args.command == "scan" and args.upload and (not args.name or not args.email):
        parser.error("--upload requires --name and --email")
    try:
        if args.command == "generate-patch":
            from .migration_patch import generate_patch as draft_patch
            print(f"Generated {draft_patch(args.repository, args.target, args.output)} patch bytes for review.")
            return 0
        if args.command == "prepare-embeddings":
            from .semantic import MODEL_NAME, SemanticUnavailable, prepare_model
            try:
                prepare_model()
            except SemanticUnavailable as error:
                print(error, file=sys.stderr)
                return 1
            print(f"Prepared {MODEL_NAME}.")
            return 0
        if args.command == "jobs":
            from .jobs import job_status, submit as submit_job, work
            if args.job_command == "submit":
                print(json.dumps(submit_job(args.queue, args.baseline, args.candidate, args.image, args.question)))
            elif args.job_command == "status":
                print(json.dumps(job_status(args.queue, args.id), indent=2))
            else:
                try:
                    work(args.queue, args.watch)
                except KeyboardInterrupt:
                    return 130
            return 0
        if args.command == "export-patch":
            from .patches import export_patch
            print(f"Exported {export_patch(args.repository, args.baseline, args.candidate, args.output)} patch bytes.")
            return 0
        if args.command == "migration-review":
            from .workflow import compare_revisions, migration_review
            report = inventory(args.candidate)
            result = migration_review(report, args.question, semantic=args.semantic)
            if args.baseline:
                compare_revisions(result, args.baseline, args.candidate, args.image)
            print(json.dumps(result, indent=2))
            return 1 if result["stages"][-1]["status"] == "failed" else 0
        if args.command == "verify-migration":
            from .verification import verify_revision
            baseline = verify_revision(args.baseline, args.image)
            candidate = verify_revision(args.candidate, args.image)
            print(json.dumps({"image": args.image, "baseline": baseline, "candidate": candidate,
                              "workload": "Python unittest discovery", "runs_per_revision": 1}, indent=2))
            return 1 if baseline["exit_code"] or candidate["exit_code"] else 0
        if args.command != "scan" or args.upload:
            from .config import load_config
            load_config(args.env_file)
        if args.command == "ask":
            from .rag import answer
            result = answer(args.question, use_model=args.generate)
            print(json.dumps(result, indent=2))
            return 2 if args.generate and result["mode"] != "generated" else 0
        if args.command in {"db-check", "db-migrate", "db-seed-knowledge"}:
            from .database import check_database, migrate as apply_migrations, seed_knowledge
            if args.command == "db-check":
                check_database()
                print("Database connection successful (TLS required).")
            else:
                if args.command == "db-seed-knowledge":
                    sources, passages = seed_knowledge()
                    print(f"Seeded {sources} knowledge sources and {passages} cited passages.")
                else:
                    applied = apply_migrations(args.directory)
                    print("Applied: " + ", ".join(applied) if applied else "Database migrations already up to date.")
            return 0
        if args.command == "signup":
            from .cloud import client
            password = getpass("New account password (not database password): ")
            if password != getpass("Confirm password: "):
                raise ValueError("Passwords did not match.")
            client().auth.sign_up({"email": args.email, "password": password})
            print("Signup request submitted. Check your email if confirmation is enabled.")
            return 0
        if args.command in {"scans", "show-scan"}:
            from .cloud import sign_in, list_scans, get_scan
            connection = sign_in(args.email, getpass("Account password: "))
            try:
                result = list_scans(connection) if args.command == "scans" else get_scan(connection, str(args.scan_id))
                print(json.dumps(result, indent=2))
            finally:
                connection.auth.sign_out()
            return 0
        report = inventory(args.repository)
        payload = json.dumps(report, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as destination:
                destination.write(payload)
            print(f"Scanned {report['files_scanned']} Python files; "
                  f"{len(report['findings'])} references; {len(report['issues'])} issues. "
                  f"Report: {args.output}")
        else:
            print(payload, end="")
        if args.upload:
            from .cloud import sign_in, save_report
            connection = sign_in(args.email, getpass("Account password: "))
            try:
                scan_id = save_report(connection, args.name, report)
                print(f"Saved scan: {scan_id}", file=sys.stderr)
            finally:
                connection.auth.sign_out()
        return 2 if report["issues"] else 0
    except (OSError, ValueError) as error:
        if args.command in {"verify-migration", "migration-review", "export-patch", "generate-patch", "jobs"} or (args.command == "scan" and not args.upload):
            print(f"Error: {error}", file=sys.stderr)
        else:
            print(f"Operation failed ({type(error).__name__}). Check configuration and inputs. "
                  "Sensitive service details were omitted.", file=sys.stderr)
        return 1
    except Exception as error:
        # SDK/driver exceptions can include URLs, credentials or request contents.
        print(f"Operation failed ({type(error).__name__}). Check configuration, account access, "
              "and connectivity. Sensitive service details were omitted.", file=sys.stderr)
        return 1
