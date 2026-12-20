"""Build a defensive migration review from static inventory evidence."""

from collections import defaultdict
from pathlib import Path

from .assessment import assess
from .knowledge import load_corpus, retrieve, tokens
from .verification import verify_revision


def compare_revisions(result: dict, baseline: Path, candidate: Path, image: str) -> str:
    result["verification"] = {
        "baseline": verify_revision(baseline, image),
        "candidate": verify_revision(candidate, image),
        "image": image,
    }
    comparison = result["verification"]
    status = "failed" if comparison["baseline"]["exit_code"] or comparison["candidate"]["exit_code"] else "passed"
    result["stages"][-1]["status"] = status
    return status


def migration_review(report: dict, question: str = "", corpus: dict | None = None, *, semantic: bool = False) -> dict:
    assessment = assess(report)
    corpus = corpus or load_corpus()
    sources = {source["id"]: source for source in corpus["sources"]}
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
            "citations": [{key: sources[id_][key] for key in ("id", "title", "url")}
                          for id_ in citations if id_ in sources],
            "evidence": findings,
        })
    graph_evidence = []
    retrieval = retrieve(question, corpus=corpus, semantic=semantic) if question.strip() else None
    if question.strip():
        query_terms = set(tokens(question))
        semantic_sources = {chunk["source_id"] for chunk in retrieval["sources"]
                            if "semantic_score" in chunk} - {"nccoe-migration"}
        for task in tasks:
            matched = [finding for finding in task["evidence"]
                       if query_terms.intersection(tokens(" ".join((
                           finding["algorithm"], finding["path"], finding["symbol"]
                       ))))]
            linked = [source for source in task["citations"] if source["id"] in semantic_sources]
            if matched or linked:
                graph_evidence.append({
                    "algorithm": task["algorithm"],
                    "evidence": matched or task["evidence"][:10],
                    "sources": task["citations"] if matched else linked,
                    "match": "keyword" if matched else "linked standard",
                })
    return {
        "assessment": assessment,
        "tasks": tasks,
        "relationships": [{"path": path, "algorithms": sorted(algorithms)}
                          for path, algorithms in sorted(files.items())],
        "graph_evidence": graph_evidence,
        "retrieval": retrieval,
        "stages": [
            {"name": "Inventory", "status": "issues reported" if report["issues"] else "complete"},
            {"name": "Assessment and planning", "status": "ready for review" if tasks else "no matching evidence"},
            {"name": "Implementation", "status": "review required"},
            {"name": "Verification", "status": "pending approved candidate"},
        ],
    }
