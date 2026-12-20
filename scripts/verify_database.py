"""Live transactional schema/RLS checks. All test records are rolled back.

Run from the project root: python scripts/verify_database.py
"""

from pathlib import Path
from copy import deepcopy
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from quantumready.config import load_config
from quantumready.database import connect


def verify():
    load_config(Path(".env"))
    first, second = uuid4(), uuid4()
    report = {"schema_version": "1.0", "files_scanned": 1, "issues": [], "findings": [
        {"path": "example.py", "line": 1, "algorithm": "RSA", "symbol": "example.rsa",
         "evidence_type": "import_reference"}
    ]}
    with connect() as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute("insert into auth.users(id) values (%s), (%s)", (first, second))
                cursor.execute("set local role authenticated")
                cursor.execute("select set_config('request.jwt.claim.sub', %s, true)", (str(first),))
                cursor.execute("select public.qr_save_scan(%s, %s)", ("transactional-check", Jsonb(report)))
                scan_id = cursor.fetchone()[0]
                cursor.execute("select count(*) from public.qr_findings where scan_id = %s", (scan_id,))
                assert cursor.fetchone()[0] == 1, "Owner must see saved finding"
                # Repeat save exercises repository upsert and creates a second scan.
                cursor.execute("select public.qr_save_scan(%s, %s)", ("transactional-check", Jsonb(report)))
                cursor.execute("select count(*) from public.qr_repositories")
                assert cursor.fetchone()[0] == 1, "Repository upsert must reuse the owner/name pair"
                invalid_report = deepcopy(report)
                invalid_report["findings"][0]["line"] = -1
                try:
                    with connection.transaction():
                        cursor.execute("select public.qr_save_scan(%s, %s)",
                                       ("transactional-check", Jsonb(invalid_report)))
                except psycopg.errors.CheckViolation:
                    pass
                else:
                    raise AssertionError("Invalid finding must reject the whole scan")
                cursor.execute("select count(*) from public.qr_scans")
                assert cursor.fetchone()[0] == 2, "Failed save must not leave a partial scan"
                cursor.execute("select set_config('request.jwt.claim.sub', %s, true)", (str(second),))
                for table in ("qr_repositories", "qr_scans", "qr_findings"):
                    cursor.execute(psycopg.sql.SQL("select count(*) from public.{}").format(psycopg.sql.Identifier(table)))
                    assert cursor.fetchone()[0] == 0, "Other user's records must be hidden"
                try:
                    with connection.transaction():
                        cursor.execute("insert into public.qr_repositories(owner_id, name) values (%s, 'forged')", (first,))
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError("Forged ownership must be rejected")
                try:
                    with connection.transaction():
                        cursor.execute("""insert into public.qr_findings
                            (scan_id, path, line, algorithm, symbol, evidence_type)
                            values (%s, 'forged.py', 1, 'RSA', 'rsa', 'import_reference')""", (scan_id,))
                except psycopg.errors.ForeignKeyViolation:
                    pass
                else:
                    raise AssertionError("Cross-owner scan association must be rejected")
                cursor.execute("set local role anon")
                try:
                    with connection.transaction():
                        cursor.execute("select * from public.qr_scans")
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError("Anonymous access must be rejected")
        finally:
            connection.rollback()
    print("PASS: scan save, failed-save rollback, repository reuse, owner access, cross-user isolation, "
          "forged-owner rejection, cross-owner association rejection, anonymous denial. Test records rolled back.")


if __name__ == "__main__":
    try:
        verify()
    except Exception as error:
        print(f"Verification failed ({type(error).__name__}); sensitive details omitted.")
        raise SystemExit(1)
