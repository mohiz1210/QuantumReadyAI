"""Explainable inventory triage; findings are leads, not vulnerability verdicts."""

from collections import Counter

PUBLIC_KEY = {
    "RSA": ("quantum_sensitive_public_key", "High migration priority", "NIST standardized post-quantum signatures use ML-DSA (FIPS 204) or SLH-DSA (FIPS 205); key establishment can use ML-KEM (FIPS 203). Confirm protocol role and interoperability before planning changes."),
    "EC": ("quantum_sensitive_public_key", "High migration priority", "Elliptic-curve key establishment and signatures are quantum-sensitive. Identify whether this reference performs key agreement or signing before selecting a migration path."),
    "DH": ("quantum_sensitive_key_establishment", "High migration priority", "Finite-field Diffie-Hellman key establishment is quantum-sensitive. Inventory the protocol and interoperability requirements before evaluating a KEM migration."),
    "X25519": ("quantum_sensitive_key_establishment", "High migration priority", "X25519 is an elliptic-curve key-agreement mechanism. Confirm protocol use and peers before evaluating a post-quantum KEM migration."),
    "X448": ("quantum_sensitive_key_establishment", "High migration priority", "X448 is an elliptic-curve key-agreement mechanism. Confirm protocol use and peers before evaluating a post-quantum KEM migration."),
    "Ed25519": ("quantum_sensitive_signature", "High migration priority", "Ed25519 is a public-key signature algorithm. Review signature formats, certificates, and verifier compatibility when planning migration."),
    "Ed448": ("quantum_sensitive_signature", "High migration priority", "Ed448 is a public-key signature algorithm. Review signature formats, certificates, and verifier compatibility when planning migration."),
    "AES": ("symmetric_algorithm_reference", "Context required", "AES is a symmetric cipher and has a different quantum impact from RSA and elliptic-curve public-key algorithms. Review key sizes, modes, and implementation context; this import alone is not a weakness."),
    "AES-GCM": ("symmetric_algorithm_reference", "Context required", "AES-GCM is authenticated symmetric encryption. Review key management, nonce handling, and implementation context; this reference alone is not a quantum vulnerability finding."),
    "post-quantum cryptography": ("post_quantum_dependency_reference", "Compatibility review", "A dependency name alone does not establish standard conformance, version suitability, or safe use. Verify the package, release, implementation provenance, and protocol compatibility."),
    "symmetric cryptography": ("symmetric_dependency_reference", "Context required", "A symmetric cryptography package reference does not identify which algorithms or modes the application uses. Inspect call sites and key management."),
    "multiple algorithms": ("cryptography_provider_reference", "Context required", "A provider can expose many algorithms. Identify concrete algorithms, roles, configuration, and versions before assigning migration priority."),
}


def assess(report: dict) -> dict:
    findings = report.get("findings", [])
    assessed = []
    for finding in findings:
        algorithm = finding["algorithm"]
        category, priority, rationale = PUBLIC_KEY.get(algorithm, (
            "unclassified_reference", "Review required",
            "This detected reference is not mapped to a triage rule. Check the source and provider documentation manually."))
        assessed.append({**finding, "assessment": category, "priority": priority,
                         "rationale": rationale, "certainty": "algorithm_reference_only"})
    counts = Counter(item["priority"] for item in assessed)
    return {
        "assessment_version": "1.0",
        "scope": "Static API and dependency references only; no runtime, protocol, configuration, or threat-context analysis.",
        "readiness_score": None,
        "priority_counts": dict(sorted(counts.items())),
        "findings": assessed,
        "guidance": ["Priorities are triage labels, not vulnerability verdicts or compliance conclusions.",
                     "Verify call sites, deployed versions, protocol roles, configuration, and counterpart compatibility.",
                     "Public-key key establishment and signatures require different migration plans.",
                     "See retrieved NIST and NCCoE sources for cited planning guidance."],
    }
