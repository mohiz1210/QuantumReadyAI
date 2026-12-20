"""Read a bounded public GitHub archive into a temporary scanner workspace."""

from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import stat
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from time import monotonic
from zipfile import BadZipFile, ZipFile

import httpx

from .cloud import prepare_report
from .scanner import EXCLUDED, MANIFESTS, MAX_FILE_BYTES, inventory

ARCHIVE_LIMIT = 8_000_000
EXPANDED_LIMIT = 24_000_000
FILE_LIMIT = 1000
SOURCE_SUFFIXES = {".py", ".js", ".jsx", ".mjs", ".cjs", ".java"}
_slots = BoundedSemaphore(1)


class ArchiveError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def repository_coordinates(url: str) -> tuple[str, str]:
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})/?", url.strip())
    if not match:
        raise ArchiveError("Enter a public https://github.com/owner/repository URL.")
    owner, repository = match.groups()
    repository = repository.removesuffix(".git")
    if repository in {"", ".", ".."}:
        raise ArchiveError("Invalid GitHub repository name.")
    return owner, repository


def download_archive(owner: str, repository: str) -> bytes:
    deadline = monotonic() + 25
    with httpx.Client(timeout=httpx.Timeout(8), follow_redirects=False, trust_env=False) as client:
        response = client.get(f"https://api.github.com/repos/{owner}/{repository}/zipball")
        if response.status_code in {403, 429}:
            raise ArchiveError("GitHub download is temporarily unavailable. Try again later.", 503)
        url = httpx.URL(response.headers.get("location", ""))
        if (response.status_code != 302 or url.scheme != "https" or url.host != "codeload.github.com"
                or url.port not in (None, 443) or url.userinfo):
            raise ArchiveError("GitHub did not provide an archive for that public repository.")
        data = bytearray()
        with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as archive:
            if archive.status_code != 200:
                raise ArchiveError("GitHub did not return a readable archive.")
            for chunk in archive.iter_bytes(chunk_size=65536):
                if monotonic() > deadline:
                    raise ArchiveError("GitHub archive download timed out.", 408)
                data.extend(chunk)
                if len(data) > ARCHIVE_LIMIT:
                    raise ArchiveError("Repository archive exceeds the hosted download limit of 8 MB.", 413)
    return bytes(data)


def extract_sources(data: bytes, root: Path) -> list[dict]:
    issues = []
    count = total_bytes = 0
    used_paths = set()
    with ZipFile(BytesIO(data)) as archive:
        if len(archive.infolist()) > 10_000:
            raise ArchiveError("Repository archive contains too many entries.", 413)
        for member in archive.infolist():
            if member.is_dir():
                continue
            parts = member.filename.split("/")[1:]
            if not parts or any(part in EXCLUDED for part in parts):
                continue
            relative = PurePosixPath(*parts)
            if relative.suffix not in SOURCE_SUFFIXES and relative.name not in MANIFESTS:
                continue
            mode = stat.S_IFMT(member.external_attr >> 16)
            if (len(parts) > 32 or len(member.filename) > 512
                    or any(not part or part in {".", ".."} or ":" in part or "\\" in part
                    or any(ord(character) < 32 for character in part) for part in parts)
                    or mode not in {0, stat.S_IFREG} or relative.is_absolute()):
                issues.append({"path": "[archive entry]", "reason": "unsafe_archive_entry"})
                continue
            if relative in used_paths:
                raise ArchiveError("Archive contains duplicate source paths.")
            used_paths.add(relative)
            count += 1
            if count > FILE_LIMIT:
                raise ArchiveError("Repository exceeds the hosted limit of 1,000 supported files.", 413)
            if member.file_size > MAX_FILE_BYTES:
                issues.append({"path": relative.as_posix(), "reason": "file_size_limit"})
                continue
            with archive.open(member) as stream:
                content = stream.read(MAX_FILE_BYTES + 1)
            total_bytes += len(content)
            if total_bytes > EXPANDED_LIMIT or len(content) > MAX_FILE_BYTES:
                raise ArchiveError("Expanded source files exceed the hosted scan limit.", 413)
            destination = root.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as output:
                output.write(content)
    return issues


def scan_public_repository(url: str) -> dict:
    owner, repository = repository_coordinates(url)
    if not _slots.acquire(blocking=False):
        raise ArchiveError("The hosted scanner is busy. Try again shortly.", 429)
    try:
        with TemporaryDirectory(prefix="quantumready-archive-") as directory:
            root = Path(directory)
            issues = extract_sources(download_archive(owner, repository), root)
            report = prepare_report(inventory(root))
            report["issues"].extend(issues)
            report["limitations"].append("Hosted scanning uses the public default branch archive.")
            return {"name": f"{owner}/{repository}", "report": report}
    except httpx.TimeoutException:
        raise ArchiveError("GitHub archive download timed out.", 408) from None
    except (BadZipFile, httpx.HTTPError, ValueError, OSError, RuntimeError):
        raise ArchiveError("The repository archive could not be read.") from None
    finally:
        _slots.release()
