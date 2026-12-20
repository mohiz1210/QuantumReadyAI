import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from test_presentation import sample_report

APP = Path(__file__).resolve().parents[1] / "dashboard.py"


def widget(elements, label):
    return next(element for element in elements if element.label == label)


class DashboardTests(unittest.TestCase):
    def test_knowledge_retrieval_works_without_network(self):
        with patch("quantumready.rag.generate") as generation:
            app = AppTest.from_file(APP, default_timeout=20).run()
            widget(app.text_area, "Your standards question").set_value("Which standard defines ML-KEM?")
            widget(app.toggle, "Generate an answer with Hugging Face").set_value(False)
            widget(app.button, "Ask knowledge assistant").click().run()
        self.assertEqual(len(app.exception), 0)
        generation.assert_not_called()
        self.assertEqual(app.session_state["rag_result"]["mode"], "retrieval_only")
        self.assertEqual(app.session_state["rag_result"]["sources"][0]["source_id"], "fips203")

    def test_local_scan_filter_and_failed_rescan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "crypto.py").write_text("from Crypto.PublicKey import RSA\nRSA.generate(2048)\n")
            # First chart render can import large data libraries on a cold Windows install.
            app = AppTest.from_file(APP, default_timeout=60).run()
            self.assertEqual(len(app.exception), 0)
            widget(app.text_input, "Repository folder").set_value(str(root))
            widget(app.button, "Run scan").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual([metric.value for metric in app.metric], ["1", "2", "1", "0"])
            widget(app.multiselect, "Evidence types").set_value(["call_reference"]).run()
            self.assertEqual(len(app.dataframe[0].value), 1)
            widget(app.text_input, "Repository folder").set_value(str(root / "missing"))
            widget(app.button, "Run scan").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.metric), 0)
            self.assertIn("Could not scan", app.error[0].value)

    def test_login_error_does_not_expose_service_details(self):
        with patch("quantumready.cloud.sign_in", side_effect=RuntimeError("sensitive-service-value")):
            app = AppTest.from_file(APP, default_timeout=20).run()
            widget(app.text_input, "Email").set_value("test@example.com")
            widget(app.text_input, "Account password").set_value("example-password")
            widget(app.button, "Continue").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertIn("Account request failed", app.error[0].value)
            self.assertNotIn("sensitive-service-value", app.error[0].value)

    def test_save_requires_consent_and_retains_report_on_failure(self):
        with patch("quantumready.cloud.list_scans", return_value=[]), \
             patch("quantumready.cloud.save_report", side_effect=RuntimeError("private")) as save:
            app = AppTest.from_file(APP, default_timeout=20)
            app.session_state["connection"] = MagicMock()
            app.session_state["local_report"] = sample_report()
            app.run()
            widget(app.button, "Save report").click().run()
            save.assert_not_called()
            app.checkbox[0].check()
            widget(app.button, "Save report").click().run()
            save.assert_called_once()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.session_state["local_report"]["files_scanned"], 2)
            self.assertIn("Save failed", app.error[0].value)

    def test_saved_report_can_be_opened_and_signout_clears_state(self):
        history = [{"id": "scan-123", "created_at": "2026-12-20", "finding_count": 3}]
        with patch("quantumready.cloud.list_scans", return_value=history), \
             patch("quantumready.cloud.get_scan", return_value=[{"report": sample_report()}]):
            app = AppTest.from_file(APP, default_timeout=20)
            connection = MagicMock()
            app.session_state["connection"] = connection
            app.run()
            widget(app.button, "Open report").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.metric), 4)
            widget(app.button, "Sign out").click().run()
            connection.auth.sign_out.assert_called_once()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.metric), 0)
            self.assertNotIn("connection", app.session_state)
            self.assertNotIn("selected_cloud_report", app.session_state)
