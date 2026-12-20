# Implementation milestones

## 1. Inventory foundation — implemented

- Parse Python source without running repository code.
- Recognize selected cryptography imports and calls.
- Record file-and-line evidence, scan issues, and coverage limitations.
- Export versioned JSON through a local CLI.

## 2. Supabase storage — implemented

- User signup and sign-in commands.
- Repository, scan, and finding tables with ownership policies.
- Atomic scan uploads and per-user retrieval.
- Transactional database checks for access isolation and failed-save rollback.

Real account signup, confirmation-email delivery, and sign-in still need an account-level acceptance check. Database isolation tests use synthetic records rolled back after the check.

## 3. Local dashboard — implemented

- Local folder scanning and a bundled example.
- Summary metrics, algorithm chart, evidence filters, and CSV/JSON downloads.
- Account controls, explicit report uploads, and saved-report history.
- Session clearing on sign-out and recoverable errors.

The dashboard is a local workstation app. Hosted use needs isolated repository ingestion and resource limits before deployment.

## 4. Standards knowledge and retrieval — initial implementation complete

- Seven reviewed summary passages from five official NIST/NCCoE publication pages.
- Source URLs, publication metadata, review dates, corpus version, and local content checksums.
- Local BM25 retrieval exposed in the CLI and dashboard.
- Optional Hugging Face answer generation with structural citation validation.
- Insufficient-evidence handling and retrieval fallback for provider failures.
- Seven-question retrieval smoke evaluation, generation contract tests, and dashboard retrieval test.

The live inference request returned HTTP 402; generation needs usable Hugging Face inference credit/access. Local retrieval works. The corpus is manually curated and does not contain full standards PDFs. Semantic citation support, larger retrieval evaluations, and automated freshness checks remain future work.

## 5. Migration planning

- Link inventory evidence to documented library and protocol compatibility requirements.
- Produce reviewable migration plans and patches using established libraries.
- Track human decisions and implementation coverage without inventing security scores.

## 6. Isolated verification and benchmarking

- Establish an isolated execution environment before running repository tests.
- Test functional correctness and interoperability of proposed changes.
- Compare measured runtime and memory under documented workloads.
- Record environment, dependency versions, results, and known limitations.

## 7. Workflow coordination and repository graph

- Model relationships between files, functions, dependencies, and migration tasks.
- Coordinate bounded discovery, retrieval, planning, and verification stages.
- Show stage status, evidence, review decisions, and failures in the dashboard.

The Migration review tab traces query terms through file and algorithm
relationships to cited standards. It also retrieves passages from the
reviewed corpus. The CLI coordinates inventory, planning, and optional
verification of an explicit candidate. Git patch export supports reviewed
changes between commits.

The workstation job queue runs explicitly submitted baseline and candidate
comparisons unattended while a worker is active. Results and job states
persist locally. The workstation review supports optional local sentence
embeddings and expansion along cited standard relationships. Automatic
rewrites of existing protocol call sites remain open. The CLI can generate
an ML-KEM-768 adapter patch for a Python module explicitly marked for
migration. The hosted API has a container build and a Render Blueprint.
A Render account with repository access and the deployed Vercel frontend
origin are needed for the public rollout.

Cryptanalytic attacks and mathematical hardness assessments are outside this platform's scope.
