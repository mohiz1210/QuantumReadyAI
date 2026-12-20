# Cryptography inventory test project

Paste this folder's full path into the dashboard's **Repository folder** field and click **Run scan**.

Expected results:

| Metric | Expected |
| --- | ---: |
| Python files scanned | 5 |
| API references | 9 |
| Files with references | 4 |
| Scan issues | 0 |

| Algorithm filter | References |
| --- | ---: |
| RSA | 2 |
| EC | 3 |
| DH | 2 |
| AES-GCM | 2 |

Selecting only `import_reference` should show 4 records; selecting only `call_reference` should show 5. Searching for `plain_app.py` should show no records. Download CSV to export the filtered selection or JSON to export the full report.

These are static inventory fixtures, not a deliberately vulnerable application. The cryptography blocks are disabled with `if False`; no keys or parameters are generated. The scanner deliberately inventories syntactic references even in unreachable code. This demonstrates why a finding does not establish runtime use or a vulnerability. The AES-GCM file is a comparison fixture, not a security assessment.

The current platform identifies supported API references. Vulnerability classification and standards-based migration recommendations are not implemented yet.
