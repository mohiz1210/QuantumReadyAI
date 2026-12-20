"""Static inventory of known Python cryptography API references.

Source code is parsed, never imported or executed. Findings are candidates for
review, not proof of runtime use or a security assessment.
"""

import ast
import json
from pathlib import Path
import re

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
    "noble-post-quantum": "post-quantum cryptography",
    "@noble/post-quantum": "post-quantum cryptography",
    "@noble/ciphers": "symmetric cryptography",
    "node-forge": "RSA",
    "elliptic": "EC",
    "crypto-js": "symmetric cryptography",
    "bouncycastle": "multiple algorithms",
    "org.bouncycastle": "multiple algorithms",
    "org.bouncycastle.pqc": "post-quantum cryptography",
}

MANIFESTS = {
    "requirements.txt": "python-requirements", "requirements-dev.txt": "python-requirements",
    "pyproject.toml": "python-project", "Pipfile": "python-pipfile",
    "Pipfile.lock": "python-lock", "poetry.lock": "python-lock",
    "package.json": "node-package", "package-lock.json": "node-lock",
    "pnpm-lock.yaml": "node-lock", "yarn.lock": "node-lock",
    "pom.xml": "maven", "build.gradle": "gradle", "build.gradle.kts": "gradle",
}
DEPENDENCY_NAMES = {
    "cryptography": "Python cryptography library", "pycryptodome": "PyCryptodome",
    "pycryptodomex": "PyCryptodomex", "pqcrypto": "Post-quantum cryptography package",
    "liboqs-python": "liboqs Python bindings", "@noble/post-quantum": "Post-quantum cryptography package",
    "@noble/ciphers": "Noble symmetric cryptography package", "node-forge": "Forge cryptography package",
    "elliptic": "Elliptic-curve cryptography package", "crypto-js": "CryptoJS package",
    "org.bouncycastle:bcprov-jdk18on": "Bouncy Castle cryptography provider",
    "bcprov-jdk18on": "Bouncy Castle cryptography provider", "bcprov-jdk15on": "Bouncy Castle cryptography provider",
}

JS_API = re.compile(r"\b(import\s+(?:[^;\n]*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)['\"]")
JAVA_API = re.compile(r"\bimport\s+(org\.bouncycastle(?:\.[\w.*]+)?)\s*;")


def manifest_findings(path: Path, relative: str) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    findings = []
    def add(line: int, name: str, version: str = "") -> None:
        package = name.casefold()
        label = DEPENDENCY_NAMES.get(package)
        if not label:
            return
        findings.append({"path": relative, "line": line, "algorithm": "dependency",
                         "symbol": f"{label} {version}".strip(), "evidence_type": "dependency_reference"})
    filename = path.name
    if filename == "package.json":
        try:
            document = json.loads(text)
        except (ValueError, TypeError):
            return []
        for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            entries = document.get(group, {})
            if isinstance(entries, dict):
                for name, version in entries.items():
                    if name.casefold() in DEPENDENCY_NAMES:
                        # The package file is structured; report the package name and declared range.
                        add(1, name, str(version))
        return findings
    if filename == "requirements.txt":
        for line_number, row in enumerate(text.splitlines(), 1):
            match = re.match(r"\s*([A-Za-z0-9_.-]+)\s*(?:\[[^]]+\])?\s*([^#;]*)", row)
            if match:
                add(line_number, match.group(1), match.group(2).strip())
    elif filename in {"package-lock.json", "Pipfile.lock"}:
        for line_number, row in enumerate(text.splitlines(), 1):
            for name in DEPENDENCY_NAMES:
                if re.search(r"[\"']" + re.escape(name) + r"[\"']\s*:", row, re.I):
                    version = re.search(r"[\"']version[\"']\s*:\s*[\"']([^\"']+)", row)
                    add(line_number, name, version.group(1) if version else "")
    elif filename == "pyproject.toml":
        for line_number, row in enumerate(text.splitlines(), 1):
            match = re.match(r"\s*['\"]?([A-Za-z0-9_.-]+)['\"]?\s*(?:[=<>!~]|\])", row)
            if match:
                add(line_number, match.group(1), row.split("=", 1)[-1].strip().strip("'\""))
    elif filename == "Pipfile":
        for line_number, row in enumerate(text.splitlines(), 1):
            match = re.match(r"\s*([A-Za-z0-9_.-]+)\s*=\s*['\"]([^\"']+)", row)
            if match:
                add(line_number, match.group(1), match.group(2))
    elif filename == "pom.xml":
        for match in re.finditer(r"(?s)<dependency>.*?<groupId>\s*([^<]+)</groupId>.*?<artifactId>\s*([^<]+)</artifactId>.*?</dependency>", text):
            line_number = text.count("\n", 0, match.start()) + 1
            group, artifact = match.group(1).strip(), match.group(2).strip()
            if group == "org.bouncycastle":
                add(line_number, f"{group}:{artifact}")
    else:
        for line_number, row in enumerate(text.splitlines(), 1):
            for name in DEPENDENCY_NAMES:
                if re.search(r"\b" + re.escape(name) + r"\b", row, re.I):
                    add(line_number, name)
    return findings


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
    manifests_scanned = 0
    # Do not traverse symlinked directories or excluded environment/build trees.
    for directory, dirs, files in root.walk(on_error=lambda error: issues.append(
        {"path": str(error.filename), "reason": "directory_read_error"}
    )):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not (directory / d).is_symlink())
        for filename in sorted(files):
            path = directory / filename
            if path.name not in MANIFESTS and path.suffix not in {".py", ".js", ".jsx", ".mjs", ".cjs", ".java"}:
                continue
            relative = path.relative_to(root).as_posix()
            try:
                if path.is_symlink():
                    issues.append({"path": relative, "reason": "symlink_skipped"})
                    continue
                if path.name in MANIFESTS:
                    if path.stat().st_size > MAX_FILE_BYTES:
                        issues.append({"path": relative, "reason": "file_size_limit"})
                        continue
                    findings.extend(manifest_findings(path, relative))
                    manifests_scanned += 1
                    continue
                with path.open("rb") as source:
                    data = source.read(MAX_FILE_BYTES + 1)
                if len(data) > MAX_FILE_BYTES:
                    issues.append({"path": relative, "reason": "file_size_limit"})
                    continue
                # JavaScript and Java are scanned by language-specific import rules.
                # Parse Python only after those branches.
                if path.suffix not in {".js", ".jsx", ".mjs", ".cjs", ".java"}:
                    tree = ast.parse(data, filename=relative)
                else:
                    tree = None
            except (OSError, SyntaxError, ValueError) as error:
                issues.append({"path": relative, "reason": type(error).__name__})
                continue
            scanned += 1
            if path.suffix in {".js", ".jsx", ".mjs", ".cjs"}:
                try:
                    source_text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    issues.append({"path": relative, "reason": "UnicodeDecodeError"})
                    continue
                for match in JS_API.finditer(source_text):
                    specifier = match.group(2)
                    package = "/".join(specifier.split("/")[:2]) if specifier.startswith("@") else specifier.split("/")[0]
                    if algorithm := identify(package):
                        findings.append({"path": relative, "line": source_text.count("\n", 0, match.start()) + 1,
                                         "algorithm": algorithm, "symbol": package,
                                         "evidence_type": "import_reference"})
                continue
            if path.suffix == ".java":
                source_text = data.decode("utf-8-sig", errors="replace")
                for match in JAVA_API.finditer(source_text):
                    findings.append({"path": relative, "line": source_text.count("\n", 0, match.start()) + 1,
                                     "algorithm": "multiple algorithms", "symbol": match.group(1),
                                     "evidence_type": "import_reference"})
                continue
            if tree is None:
                continue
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
    return {"schema_version": "1.1", "root": str(root), "files_scanned": scanned,
            "manifests_scanned": manifests_scanned,
            "findings": findings, "issues": issues,
            "limitations": ["Python, JavaScript, Java imports, and selected dependency manifests only; known API patterns only.",
                            "Import aliases are resolved at file level; shadowing and scopes may produce false positives.",
                            "Dynamic imports, wrappers, runtime use, transitive dependency trees, and package vulnerability databases are not analyzed.",
                            "Inventory candidates are not a security or cryptographic hardness assessment."]}
