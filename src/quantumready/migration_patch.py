"""Generate a reviewable source patch for an explicitly marked Python adapter."""

from difflib import unified_diff
from pathlib import Path, PurePosixPath
import re


MARKER = "# quantumready: generate mlkem768-adapter"

ADAPTER = '''"""ML-KEM-768 adapter using the cryptography library (47 or later).

The calling protocol is responsible for authenticating the peer public key,
binding negotiation to the exchange, and deriving application keys.
"""

from cryptography.hazmat.primitives.asymmetric.mlkem import (
    MLKEM768PrivateKey,
    MLKEM768PublicKey,
)


def generate_recipient_key() -> tuple[MLKEM768PrivateKey, bytes]:
    private_key = MLKEM768PrivateKey.generate()
    return private_key, private_key.public_key().public_bytes_raw()


def encapsulate(authenticated_public_key: bytes) -> tuple[bytes, bytes]:
    """Return (ciphertext, shared_secret) for an authenticated recipient."""
    public_key = MLKEM768PublicKey.from_public_bytes(authenticated_public_key)
    shared_secret, ciphertext = public_key.encapsulate()
    return ciphertext, shared_secret


def decapsulate(private_key: MLKEM768PrivateKey, ciphertext: bytes) -> bytes:
    return private_key.decapsulate(ciphertext)
'''


def patch_target(target: str) -> PurePosixPath:
    relative = PurePosixPath(target)
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", target)
            or relative.as_posix() != target or relative.suffix != ".py"
            or any(part in {".", "..", ".git"} for part in relative.parts)):
        raise ValueError("Provide a repository-relative Python path using forward slashes.")
    return relative


def draft_patch(target: str) -> str:
    name = patch_target(target).as_posix()
    changes = "".join(unified_diff(
        [f"{MARKER}\n"], ADAPTER.splitlines(keepends=True),
        fromfile=f"a/{name}", tofile=f"b/{name}",
    ))
    return f"diff --git a/{name} b/{name}\n{changes}"


def generate_patch(repository: Path, target: str, output: Path) -> int:
    """Replace an exact opt-in stub with an adapter without applying the patch."""
    relative = patch_target(target)
    root = repository.resolve(strict=True)
    source = root.joinpath(*relative.parts)
    if source.resolve(strict=True) != source or not source.is_file():
        raise ValueError("Select a regular Python stub inside the repository.")
    with source.open("rb") as stream:
        original = stream.read(len(MARKER) + 3)
    if original not in {f"{MARKER}\n".encode(), f"{MARKER}\r\n".encode()}:
        raise ValueError(f"The selected file must contain exactly this line: {MARKER}")

    patch = draft_patch(target).encode("utf-8")
    with output.open("xb") as destination:
        destination.write(patch)
    return len(patch)
