"""User-scoped Supabase operations. Never uses the privileged database URL."""

from copy import deepcopy

from supabase import create_client

from .config import required


def client():
    return create_client(required("SUPABASE_URL"), required("SUPABASE_PUBLISHABLE_KEY"))


def sign_in(email: str, password: str):
    connection = client()
    response = connection.auth.sign_in_with_password({"email": email, "password": password})
    if not response.session or not response.user:
        raise ValueError("Sign-in did not return an authenticated session.")
    return connection


def prepare_report(report: dict) -> dict:
    """Remove the local absolute root; retain relative file evidence."""
    cleaned = deepcopy(report)
    cleaned.pop("root", None)
    # Directory traversal errors can contain absolute operating-system paths.
    for issue in cleaned.get("issues", []):
        if issue.get("reason") == "directory_read_error":
            issue["path"] = "[directory unavailable]"
    return cleaned


def save_report(connection, name: str, report: dict) -> str:
    return connection.rpc("qr_save_scan", {
        "repository_name": name,
        "scan_report": prepare_report(report),
    }).execute().data


def list_scans(connection) -> list:
    return connection.table("qr_scans").select(
        "id,repository_id,created_at,files_scanned,finding_count,issue_count"
    ).order("created_at", desc=True).limit(50).execute().data


def get_scan(connection, scan_id: str) -> list:
    return connection.table("qr_scans").select("*").eq("id", scan_id).execute().data
