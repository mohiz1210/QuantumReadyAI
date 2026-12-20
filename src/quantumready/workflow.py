"""Build a defensive migration review from static inventory evidence."""

from collections import defaultdict

from .assessment import assess
from .knowledge import load_corpus


def migration_review(report: dict) -> dict:
    assessment = assess(report)
    sources = {source["id"]: source for source in load_corpus()["sources"]}
    evidence = defaultdict(list)
    files = defaultdict(set)
    for finding in assessment["findings"]:
        algorithm = finding["algorithm"]
        evidence[algorithm].append(finding)
        files[finding["path"]].add(algorithm)

    tasks = []
    for algorithm, findings in sorted(evidence.items()):
        finding = findings[0]
        category = finding["assessment"]
        citations = ["nccoe-migration"]
        if category in {"quantum_sensitive_key_establishment", "quantum_sensitive_public_key"}:
            citations.extend(["fips203", "sp800227"])
        if category in {"quantum_sensitive_signature", "quantum_sensitive_public_key"}:
            citations.extend(["fips204", "fips205"])
        tasks.append({
            "algorithm": algorithm,
            "priority": finding["priority"],
            "rationale": finding["rationale"],
            "steps": [
                "Confirm deployed call sites, protocol role, library version, and counterpart support.",
                "Select a supported provider and protocol profile after reviewing the cited standards.",
                "Define functional, interoperability, and rollout acceptance checks before approving a change.",
            ],
            "citations": [{key: sources[id_][key] for key in ("id", "title", "url")} for id_ in citations],
            "evidence": findings,
        })
    return {
        "assessment": assessment,
        "tasks": tasks,
        "relationships": [{"path": path, "algorithms": sorted(algorithms)}
                          for path, algorithms in sorted(files.items())],
        "stages": [
            {"name": "Inventory", "status": "issues reported" if report["issues"] else "complete"},
            {"name": "Assessment and planning", "status": "ready for review" if tasks else "no matching evidence"},
            {"name": "Implementation", "status": "review required"},
            {"name": "Verification", "status": "pending approved candidate"},
        ],
    }
