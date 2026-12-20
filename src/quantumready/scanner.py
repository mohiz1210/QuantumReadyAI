"""Static inventory of known Python cryptography API references.

Source code is parsed, never imported or executed. Findings are candidates for
review, not proof of runtime use or a security assessment.
"""

import ast
from pathlib import Path

EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist"}
MAX_FILE_BYTES = 1_000_000
APIS = {
    "cryptography.hazmat.primitives.asymmetric.rsa": "RSA",
    "cryptography.hazmat.primitives.asymmetric.ec": "EC",
    "cryptography.hazmat.primitives.asymmetric.dh": "DH",
    "cryptography.hazmat.primitives.asymmetric.x25519": "X25519",
    "cryptography.hazmat.primitives.asymmetric.x448": "X448",
    "cryptography.hazmat.primitives.asymmetric.ed25519": "Ed25519",
    "cryptography.hazmat.primitives.asymmetric.ed448": "Ed448",
    "cryptography.hazmat.primitives.ciphers.algorithms.AES": "AES",
    "cryptography.hazmat.primitives.ciphers.aead.AESGCM": "AES-GCM",
    "Crypto.PublicKey.RSA": "RSA",
    "Crypto.PublicKey.ECC": "EC",
    "Crypto.Cipher.AES": "AES",
    "Cryptodome.PublicKey.RSA": "RSA",
    "Cryptodome.PublicKey.ECC": "EC",
    "Cryptodome.Cipher.AES": "AES",
}


def identify(symbol: str) -> str | None:
    for api, algorithm in APIS.items():
        if symbol == api or symbol.startswith(api + "."):
            return algorithm
    return None


def inventory(root: Path) -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Repository directory does not exist: {root}")
    findings, issues = [], []
    scanned = 0
    # Do not traverse symlinked directories or excluded environment/build trees.
    for directory, dirs, files in root.walk(on_error=lambda error: issues.append(
        {"path": str(error.filename), "reason": "directory_read_error"}
    )):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not (directory / d).is_symlink())
        for filename in sorted(files):
            path = directory / filename
            if path.suffix != ".py":
                continue
            relative = path.relative_to(root).as_posix()
            try:
                if path.is_symlink():
                    issues.append({"path": relative, "reason": "symlink_skipped"})
                    continue
                with path.open("rb") as source:
                    data = source.read(MAX_FILE_BYTES + 1)
                if len(data) > MAX_FILE_BYTES:
                    issues.append({"path": relative, "reason": "file_size_limit"})
                    continue
                tree = ast.parse(data, filename=relative)
            except (OSError, SyntaxError, ValueError) as error:
                issues.append({"path": relative, "reason": type(error).__name__})
                continue
            scanned += 1
            aliases = {}
            for node in ast.walk(tree):
                symbols = []
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        aliases[alias.asname or alias.name.split(".")[0]] = (
                            alias.name if alias.asname else alias.name.split(".")[0]
                        )
                        symbols.append(alias.name)
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    for alias in node.names:
                        symbol = node.module + "." + alias.name
                        aliases[alias.asname or alias.name] = symbol
                        symbols.append(symbol)
                for symbol in symbols:
                    if algorithm := identify(symbol):
                        findings.append({"path": relative, "line": node.lineno,
                                         "algorithm": algorithm, "symbol": symbol,
                                         "evidence_type": "import_reference"})
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                parts, expression = [], node.func
                while isinstance(expression, ast.Attribute):
                    parts.insert(0, expression.attr)
                    expression = expression.value
                if not isinstance(expression, ast.Name) or expression.id not in aliases:
                    continue
                symbol = ".".join([aliases[expression.id], *parts])
                if algorithm := identify(symbol):
                    findings.append({"path": relative, "line": node.lineno,
                                     "algorithm": algorithm, "symbol": symbol,
                                     "evidence_type": "call_reference"})
    findings.sort(key=lambda item: (item["path"], item["line"], item["symbol"]))
    return {"schema_version": "1.0", "root": str(root), "files_scanned": scanned,
            "findings": findings, "issues": issues,
            "limitations": ["Python only; known API patterns only.",
                            "Import aliases are resolved at file level; shadowing and scopes may produce false positives.",
                            "Dynamic imports, wrappers, runtime use, and dependencies are not analyzed.",
                            "Inventory candidates are not a security or cryptographic hardness assessment."]}
