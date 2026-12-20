"""Run a reviewed Python test suite in a constrained local container."""

from pathlib import Path
import json
import re
import subprocess
from uuid import uuid4


HARNESS = """
import json, resource, subprocess, sys, time
started = time.monotonic()
runner = '''
import sys, unittest
suite = unittest.defaultTestLoader.discover("/repository/tests")
if not suite.countTestCases():
    sys.exit("No tests discovered.")
sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
'''
result = subprocess.run([sys.executable, "-c", runner],
                        stdout=sys.stderr, check=False)
print(json.dumps({"exit_code": result.returncode, "elapsed_seconds": time.monotonic() - started,
                  "peak_test_process_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}))
"""


def validate_revision(directory: Path, image: str) -> Path:
    directory = directory.resolve(strict=True)
    if not directory.is_dir() or not (directory / "tests").is_dir():
        raise ValueError("Each revision needs a tests directory.")
    if "," in str(directory):
        raise ValueError("Docker bind mount paths cannot contain a comma.")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("Provide the full image ID of a locally built or reviewed Linux Python test image.")
    return directory


def verify_revision(directory: Path, image: str) -> dict:
    directory = validate_revision(directory, image)
    name = f"qr-verify-{uuid4().hex}"
    command = [
        "docker", "run", "--rm", "--name", name, "--pull=never",
        "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--user=65534:65534",
        "--pids-limit=64", "--memory=512m", "--cpus=1",
        "--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=64m",
        "--mount", f"type=bind,src={directory},dst=/repository,readonly",
        "--workdir=/repository", "--env=PYTHONDONTWRITEBYTECODE=1",
        "--env=PYTHONPATH=/repository/src:/repository", "--entrypoint=python",
        image, "-c", HARNESS,
    ]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=None, text=True,
                                timeout=120, check=False)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=10, check=False)
        raise ValueError("Verification exceeded 120 seconds.") from None
    if result.returncode:
        raise ValueError("Docker could not run the test harness. Check the Linux engine and image ID.")
    return json.loads(result.stdout)
