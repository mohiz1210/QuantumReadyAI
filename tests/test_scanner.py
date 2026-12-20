import tempfile
import unittest
from pathlib import Path

from quantumready.scanner import inventory


class InventoryTests(unittest.TestCase):
    def test_aliases_comments_and_no_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sample.py").write_text(
                "from cryptography.hazmat.primitives.asymmetric import rsa as r\n"
                "r.generate_private_key(public_exponent=65537, key_size=2048)\n"
                "# RSA in a comment is not evidence\n"
                "raise RuntimeError('must never execute')\n", encoding="utf-8")
            report = inventory(root)
            self.assertEqual(report["files_scanned"], 1)
            self.assertEqual([(f["line"], f["evidence_type"]) for f in report["findings"]],
                             [(1, "import_reference"), (2, "call_reference")])
            self.assertEqual(report["issues"], [])

    def test_exclusion_and_parse_errors(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".venv").mkdir()
            (root / ".venv" / "ignore.py").write_text("invalid syntax!")
            (root / "broken.py").write_text("def broken(")
            (root / "plain.py").write_text("message = 'RSA AES ECC'\n")
            report = inventory(root)
            self.assertEqual(report["files_scanned"], 1)
            self.assertEqual(report["findings"], [])
            self.assertEqual(report["issues"], [{"path": "broken.py", "reason": "SyntaxError"}])

    def test_missing_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                inventory(Path(temporary) / "missing")

    def test_manifest_and_javascript_and_java_references(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "requirements.txt").write_text("cryptography>=43\nrequests==2\n", encoding="utf-8")
            (root / "package.json").write_text('{"dependencies":{"@noble/post-quantum":"^0.4.0","unrelated":"1"}}', encoding="utf-8")
            (root / "crypto.js").write_text("import { ml_kem } from '@noble/post-quantum';\nconst rsa = require('node-forge');\n", encoding="utf-8")
            (root / "Keys.java").write_text("import org.bouncycastle.pqc.crypto.mlkem.MLKEMParameters;\n", encoding="utf-8")
            report = inventory(root)
            self.assertEqual(report["files_scanned"], 2)
            self.assertEqual(report["manifests_scanned"], 2)
            self.assertEqual(report["issues"], [])
            self.assertEqual({f["algorithm"] for f in report["findings"]},
                             {"dependency", "post-quantum cryptography", "RSA", "multiple algorithms"})
            self.assertEqual(sum(f["evidence_type"] == "dependency_reference" for f in report["findings"]), 2)


if __name__ == "__main__":
    unittest.main()
