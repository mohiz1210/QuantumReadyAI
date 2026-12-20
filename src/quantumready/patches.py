"""Export a reviewable patch between two local Git revisions."""

from pathlib import Path
import subprocess


def export_patch(repository: Path, baseline: str, candidate: str, output: Path) -> int:
    def resolve(revision: str) -> str:
        resolved = subprocess.run(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"],
            cwd=repository, capture_output=True, text=True, timeout=15, check=False,
        )
        if resolved.returncode:
            raise ValueError("Both revisions must refer to commits in the selected repository.")
        return resolved.stdout.strip()

    before, after = resolve(baseline), resolve(candidate)
    result = subprocess.run(
        ["git", "diff", "--no-ext-diff", "--no-textconv", "--no-color",
         "--binary", "--full-index", before, after, "--"],
        cwd=repository, capture_output=True, timeout=60, check=False,
    )
    if result.returncode or not result.stdout:
        raise ValueError("No patch was produced. Check that the revisions have different contents.")
    with output.open("xb") as destination:
        destination.write(result.stdout)
    return len(result.stdout)
