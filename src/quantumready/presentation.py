"""Pure report helpers shared by the dashboard and tests."""

from collections import Counter
import csv
import io

FIELDS = ("path", "line", "algorithm", "symbol", "evidence_type")


def validate_report(report: dict) -> None:
    if not isinstance(report, dict) or report.get("schema_version") not in ("1.0", "1.1"):
        raise ValueError("Unsupported scan report version.")
    if type(report.get("files_scanned")) is not int or report["files_scanned"] < 0:
        raise ValueError("Invalid scanned file count.")
    if not isinstance(report.get("findings"), list) or not isinstance(report.get("issues"), list):
        raise ValueError("Invalid findings or issues.")
    for finding in report["findings"]:
        if not isinstance(finding, dict) or any(field not in finding for field in FIELDS):
            raise ValueError("Invalid finding.")
        if type(finding["line"]) is not int or finding["line"] < 1:
            raise ValueError("Invalid finding line.")
        if any(not isinstance(finding[field], str) for field in FIELDS if field != "line"):
            raise ValueError("Invalid finding text.")
    if any(not isinstance(issue, dict) or not isinstance(issue.get("path"), str)
           or not isinstance(issue.get("reason"), str) for issue in report["issues"]):
        raise ValueError("Invalid scan issue.")
    if not isinstance(report.get("limitations", []), list) or any(
        not isinstance(item, str) for item in report.get("limitations", [])
    ):
        raise ValueError("Invalid report limitations.")


def summarize(report: dict) -> dict:
    validate_report(report)
    return {
        "files_scanned": report["files_scanned"],
        "references": len(report["findings"]),
        "files_with_references": len({finding["path"] for finding in report["findings"]}),
        "issues": len(report["issues"]),
        "algorithms": dict(sorted(Counter(f["algorithm"] for f in report["findings"]).items())),
    }


def filter_findings(findings: list[dict], algorithms: list[str], evidence: list[str], query: str) -> list[dict]:
    query = query.strip().casefold()
    return [finding for finding in findings
            if finding["algorithm"] in algorithms and finding["evidence_type"] in evidence
            and (not query or query in finding["path"].casefold() or query in finding["symbol"].casefold())]


def findings_csv(findings: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    for finding in findings:
        # Make exported cells text when spreadsheet software might interpret a formula.
        row = {field: finding[field] for field in FIELDS}
        for field, value in row.items():
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                row[field] = "'" + value
        writer.writerow(row)
    return output.getvalue()
