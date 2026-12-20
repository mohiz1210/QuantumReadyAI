import unittest

from quantumready.cloud import prepare_report


class CloudReportTests(unittest.TestCase):
    def test_upload_removes_absolute_paths_without_mutating_local_report(self):
        report = {"root": "C:/private/project", "findings": [{"path": "src/app.py"}],
                  "issues": [{"path": "C:/private/blocked", "reason": "directory_read_error"}]}
        cleaned = prepare_report(report)
        self.assertNotIn("root", cleaned)
        self.assertEqual(cleaned["findings"][0]["path"], "src/app.py")
        self.assertEqual(cleaned["issues"][0]["path"], "[directory unavailable]")
        self.assertEqual(report["root"], "C:/private/project")
        self.assertEqual(report["issues"][0]["path"], "C:/private/blocked")
