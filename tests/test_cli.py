import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from quantumready.cli import main


class CommandTests(unittest.TestCase):
    def test_upload_requires_explicit_account_and_label(self):
        with patch("sys.argv", ["quantumready", "scan", ".", "--upload"]), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as failure:
                main()
        self.assertEqual(failure.exception.code, 2)

    def test_cloud_failures_do_not_expose_exception_details(self):
        output = io.StringIO()
        with patch("sys.argv", ["quantumready", "db-check"]), \
             patch("quantumready.config.load_config"), \
             patch("quantumready.database.check_database", side_effect=ValueError("secret-connection-value")), \
             redirect_stderr(output), redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 1)
        self.assertNotIn("secret-connection-value", output.getvalue())
