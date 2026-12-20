import csv
import io
import unittest

from quantumready.presentation import filter_findings, findings_csv, summarize, validate_report


def sample_report():
    return {"schema_version": "1.0", "files_scanned": 2, "issues": [], "findings": [
        {"path": "src/keys.py", "line": 1, "algorithm": "RSA", "symbol": "crypto.rsa",
         "evidence_type": "import_reference"},
        {"path": "src/keys.py", "line": 4, "algorithm": "RSA", "symbol": "crypto.rsa.generate",
         "evidence_type": "call_reference"},
        {"path": "src/cipher.py", "line": 2, "algorithm": "AES", "symbol": "crypto.AES",
         "evidence_type": "import_reference"},
    ]}


class PresentationTests(unittest.TestCase):
    def test_summary_distinguishes_references_and_files(self):
        summary = summarize(sample_report())
        self.assertEqual(summary["references"], 3)
        self.assertEqual(summary["files_with_references"], 2)
        self.assertEqual(summary["algorithms"], {"AES": 1, "RSA": 2})

    def test_combined_filters_and_empty_selection(self):
        findings = sample_report()["findings"]
        filtered = filter_findings(findings, ["RSA"], ["call_reference"], "KEYS.PY")
        self.assertEqual([f["line"] for f in filtered], [4])
        self.assertEqual(filter_findings(findings, [], ["call_reference"], ""), [])

    def test_csv_neutralizes_formulas_and_preserves_quoted_paths(self):
        findings = sample_report()["findings"]
        findings[0]["path"] = '=HYPERLINK("example")'
        findings[1]["path"] = 'src/with,comma.py'
        rows = list(csv.DictReader(io.StringIO(findings_csv(findings))))
        self.assertTrue(rows[0]["path"].startswith("'="))
        self.assertEqual(rows[1]["path"], 'src/with,comma.py')

    def test_malformed_saved_report_is_rejected(self):
        report = sample_report()
        report["findings"][0]["line"] = "not a line number"
        with self.assertRaises(ValueError):
            validate_report(report)
