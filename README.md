# QuantumReady AI

Agentic RAG-Based Post-Quantum Cryptographic Discovery, Migration and Verification Platform.

## Milestone 1: local inventory

Python 3.12 virtual environment and a working static inventory CLI. Local scanning needs no network access or model credentials. The scanner reads Python source without executing it and reports recognizable cryptography imports and calls with file and line evidence. Supabase integration adds the official Python SDK, a PostgreSQL driver, and environment-file loading.

In PowerShell, from the project directory:

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "$PWD\src"
python -m quantumready scan .
python -m unittest discover -s tests -v
```

Activation is optional; direct execution works too:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m quantumready scan C:\path\to\repository --output reports\inventory.json
```

Reports are written only to new files to avoid overwriting prior evidence. Exit codes: `0` complete scan, `1` command failure, `2` incomplete scan with reported issues. Import and call references are separate evidence records, not counts of unique cryptographic implementations.

The scanner currently recognizes selected `cryptography`, `Crypto`, and `Cryptodome` APIs. It skips virtual environments, build directories, symbolic links, and Python files larger than 1 MB. It does not install or analyze target dependencies. File-level alias resolution can misidentify shadowed names, conditional imports, or names in different scopes. Dynamic imports and wrapper functions can be missed. Results require human review and are not proof of runtime use, vulnerability, or quantum readiness.

## Supabase configuration

Local Supabase settings are stored in `.env`, which is excluded from Git. `.env.example` documents the variable names without project credentials. The database URL uses the Supabase session pooler and requires TLS. URL-encode special characters in the database password. Rotate any password shared in chat and update your local `.env`.

Install the project and its locked dependencies with `uv sync --locked`. The included `uv.lock` records the resolved package versions. The following commands assume the virtual environment is activated. Cloud commands load only `.env` from the current directory, or the file explicitly selected with `--env-file`. Existing environment variables take precedence.

```powershell
python -m quantumready db-check
python -m quantumready db-migrate
python -m quantumready signup --email you@example.com
# Confirm the signup email if Supabase requires confirmation.
python -m quantumready scan C:\path\to\repository --upload --name my-project --email you@example.com
python -m quantumready scans --email you@example.com
python -m quantumready show-scan SCAN_UUID --email you@example.com
```

Account passwords are entered through a hidden prompt and sessions are not saved to disk. Use your application account password for these prompts, not the database password. Signup can send a confirmation email; it is an explicit user command and is not run automatically during setup.

Uploads are opt-in via `--upload`. They include relative filenames, symbols, line numbers, scan metadata, and limitations; they exclude source bodies and the absolute repository root. Review filenames and symbols for sensitive project information before uploading. Incomplete scans can be uploaded but retain their issues and exit code `2`.

The `qr_repositories`, `qr_scans`, and `qr_findings` tables enforce per-user row-level access. A single invoker-rights database function saves each report and its findings atomically. Composite foreign keys prevent associating records with another owner's repository or scan. Anonymous access is denied. The privileged `DATABASE_URL` is used only by setup and database verification commands; application requests use the publishable key and an authenticated user session.

Migrations run transactionally and record applied filenames in the private `qr_internal` schema. Do not edit an applied migration; add a new numbered migration. Run `python scripts/verify_database.py` to check owner access, cross-user isolation, and anonymous denial against the live database using temporary records rolled back at the end. This check requires the privileged database connection. It does not verify email delivery or a real user's login flow.

Implementation references: [Supabase Python client](https://supabase.com/docs/reference/python/initializing), [row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security), and [database connections](https://supabase.com/docs/guides/database/connecting-to-postgres).

## Local dashboard

```powershell
.\start-dashboard.ps1
# Or, from the project root:
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Open `http://127.0.0.1:8501`. The dashboard binds to this computer only. Click **Scan bundled example** for a demonstration, or enter a local repository folder to scan. Filter findings by algorithm/evidence type/path/symbol, inspect file-and-line evidence, and download JSON or CSV reports. Counts distinguish API references from files containing references. A zero-result scan does not establish that the repository has no cryptography.

Sign in or create an account in the sidebar to save reports and browse your latest 50 scans. Each upload requires an explicit checkbox. JSON exports omit the absolute repository root, and CSV exports neutralize formula-like cells. Signing out clears the current session's reports and authenticated client. Browser refreshes can reset the session; unsaved reports should be downloaded. Save errors leave the local report available. If a connection drops after the server commits a save, retrying can create a duplicate scan; inspect saved history first.

This dashboard is intended for a trusted local workstation. Its repository path field accesses the server's filesystem; do not expose it publicly or deploy it as a multi-user hosted service. Hosted repository ingestion and resource isolation are future work. It does not execute target source files, install target dependencies, or use the privileged database connection for app operations.

## Vercel frontend deployment

The root `vercel.json` builds and serves the React/Vite app as a static frontend and rewrites browser routes to `index.html`. In Vercel, import this repository with the project root set to the repository root; `vercel.json` supplies the install, build, and output commands.

The React app calls `/api` on the same origin by default. For Vercel, configure the `VITE_API_BASE_URL` environment variable in Project Settings to the HTTPS origin of a separately deployed API, then redeploy. `frontend/.env.example` documents this public frontend setting; never put Hugging Face tokens, Supabase database passwords, or service-role keys in any `VITE_*` variable.

The included Dockerfile packages FastAPI in hosted mode. Build it with
`docker build -t quantumready-api .` and deploy it to a container host behind
HTTPS. Set `QR_FRONTEND_ORIGINS` to the exact frontend HTTPS origin and
`QR_API_HOSTS` to the API hostname. Both accept comma-separated values.
Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` to enable database-backed
knowledge and authenticated report history. Hosted mode supports bundled
example scans, evidence retrieval, and migration reviews. Workstation
mode supports repository scanning and optional remote answer generation.

## Deploy the API on Render

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2Fmohiz1210%2FQuantumReadyAI)

1. In the [Render dashboard](https://dashboard.render.com/), select **New → Blueprint** and connect `mohiz1210/QuantumReadyAI`. Select branch `main` and keep the Blueprint path as `render.yaml`. The Blueprint provisions one free Docker web service called `quantumready-ai-api`. [Render Blueprint setup](https://render.com/docs/infrastructure-as-code#setup)
2. Fill in these environment variables when Render prompts for values.

   | Variable | Value |
   | --- | --- |
   | `QR_FRONTEND_ORIGINS` | Your actual Vercel frontend origin, such as `https://your-project.vercel.app`. Use HTTPS and omit the trailing slash. |
   | `SUPABASE_URL` | Your Supabase project URL. |
   | `SUPABASE_PUBLISHABLE_KEY` | Your Supabase publishable key. |

3. Select **Deploy Blueprint**. When the API is live, copy the service URL shown by Render and open its `/api/health` endpoint. Expect `{"status":"ok","mode":"hosted"}`. Render supplies the API hostname automatically.
4. In the Vercel frontend project, go to **Settings → Environment Variables**. Set `VITE_API_BASE_URL` in **Production** to the Render service URL, such as `https://your-api.onrender.com`, and redeploy. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables)
5. Open the Vercel frontend, go to **Crypto inventory**, and select **Mixed crypto sample**. Sign in to scan a public GitHub repository by URL or save and reopen a report. Hosted scans read the default branch archive and cap downloads at 8 MB and supported files at 1,000. Use the workstation app for local folders.

The hosted API uses Supabase's publishable key and user sessions.
`DATABASE_URL`, service-role credentials, and `HF_TOKEN` are unnecessary
for this deployment.

### Configure Supabase Auth for the React workspace

The React workspace uses Supabase Auth for email signup, sign-in,
confirmation, password recovery, and sign-out. In Supabase **Authentication
→ URL Configuration**, set **Site URL** to the Vercel frontend origin and
add these exact **Redirect URLs**:

- `https://quantum-ready-ai.vercel.app/auth/confirm`
- `https://quantum-ready-ai.vercel.app/auth/reset`
- `http://127.0.0.1:5173/auth/confirm` for workstation testing
- `http://127.0.0.1:5173/auth/reset` for workstation testing

Add equivalent callback URLs if you use a custom domain. The frontend uses
PKCE, so complete email confirmation and recovery in the browser where the
request started. [Supabase redirect URL configuration](https://supabase.com/docs/guides/auth/redirect-urls)

Run `python -m unittest discover -s tests -v` for scanner, export, and dashboard interaction tests. Dashboard cloud operations are mocked in these tests; they do not send signup emails or verify a real account's login. Streamlit behavior follows its [forms](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form), [session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), and [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest) APIs.

## RAG knowledge assistant

Open the **Knowledge assistant** dashboard tab. Ask a question such as:

- Which standard defines ML-KEM?
- What is the difference between ML-KEM and ML-DSA?
- How does cryptographic inventory support migration planning?
- What does interoperability benchmarking cover?

The initial corpus contains seven reviewed summaries from five official NIST/NCCoE publication pages: FIPS 203, FIPS 204, FIPS 205, SP 800-227, and the NCCoE migration project. These are short, manually curated summaries, not full PDF ingestion. Sources were reviewed on December 20, 2026. Corpus versions, source links, review dates, passage IDs, and content checksums are included in results. Checksums identify local corpus bytes; they do not authenticate NIST documents.

Retrieval uses local BM25 keyword ranking. It does not require embeddings, a vector database, or a network call. Queries without matching evidence return an insufficient-evidence result. Keyword matches do not establish that a question is answerable. Search is currently designed for English questions, and the seven-question retrieval test set is only a small smoke evaluation.

For generated answers, set `HF_TOKEN` and `HF_MODEL` in the ignored `.env`. The default model is `meta-llama/Llama-3.1-8B-Instruct`, listed by the Hugging Face router when checked during setup. Availability can change. The token needs Inference Providers permission, and generation needs applicable model access and inference credits. Restart the dashboard after changing existing environment values, because environment variables take precedence over `.env`.

The app sends the question and retrieved public summaries to the Hugging Face inference router and its selected provider. It does not automatically send source files, scan reports, database credentials, or chat history. Do not include private information in a question unless you intend to send it. Generation can consume inference credits. The model returns structured paragraphs with source IDs; the app rejects missing or unknown citations and truncated or malformed responses. These checks validate structure, not whether each claim is entailed by its citations. Generated text is a draft to review against the official publications.

Switch **Generate an answer with Hugging Face** off to use local retrieval only. Missing credentials, credit/access errors, timeouts, and invalid model responses fall back to retrieved source summaries with an explanation. The live setup check returned HTTP 402 (inference credits unavailable); live generation has not been confirmed. No billing settings were changed.

CLI equivalents:

```powershell
.\.venv\Scripts\python.exe -m quantumready ask "Which standard defines ML-KEM?"
.\.venv\Scripts\python.exe -m quantumready ask "Which standard defines ML-KEM?" --generate
```

The `--generate` flag explicitly opts into the remote inference request. A requested generation that falls back returns exit code `2`. The dashboard and CLI can export the answer, retrieved passages, and citation metadata. Upstream error bodies and model reasoning fields are never displayed.

To extend the corpus, edit `src/quantumready/data/knowledge.json` with reviewed summaries and official URLs, update the review date and corpus version, and add retrieval cases in `tests/test_rag.py`. No automated crawler or arbitrary URL ingestion is exposed. Runtime retrieval does not check source freshness.

API reference: [Hugging Face chat completions](https://huggingface.co/docs/inference-providers/tasks/chat-completion).

## Planned milestones

The React **Crypto inventory → Migration review** tab builds a cited review
from the current scan. It shows evidence by algorithm, file relationships,
planning tasks, and review stages. The version 1.1 report supports selected
JavaScript and Java imports and dependency manifest references. Apply
`python -m quantumready db-migrate` before saving these reports to Supabase.

To compare an approved baseline and proposed revision, use two clean source
snapshots and the full local image ID of a reviewed Linux Python image that
already contains the test dependencies:

```powershell
python -m quantumready verify-migration .\baseline .\candidate --image sha256:IMAGE_ID
```

Both snapshots need a `tests` directory. The command runs Python unittest
discovery against both snapshots in separate containers, with no network,
read-only source mounts, and identical resource limits. It reports test
status, elapsed time, and peak test process RSS for each revision. These
single-run measurements describe the test workload. Use a dedicated worker
for code from untrusted repositories, and keep credentials outside the
mounted snapshots.

`python -m quantumready migration-review .\candidate --question "RSA"`
produces a single JSON report containing inventory assessment, relevant
file and algorithm relationships, and cited passages. Pass both
`--baseline .\baseline` and `--image sha256:IMAGE_ID` to include container
comparison results and update the verification stage.

Migration review can also combine sentence embeddings with keyword ranking.
On the workstation, install the optional extra and prepare the model once:

```powershell
uv sync --locked --extra semantic
.\.venv\Scripts\python.exe -m quantumready prepare-embeddings
.\.venv\Scripts\python.exe -m quantumready migration-review .\examples\sample_crypto_project --semantic --question "How can peers end up with the same secret?"
```

In React, select **Use semantic search** before preparing a review. The
hosted Docker image downloads MiniLM at build time and runs it inside the API
container. The workstation setup command downloads it to
`reports/embeddings`. At query time the model runs from the local cache in
either environment. Questions and passages stay within the API when it
computes embeddings. If the model is unavailable, the review falls back to
keyword matches with a notice. Retrieved standards link back to inventory
findings through their documented relationships.

The following remain planned:

- **Hosted verification** and broader automated patch generation for existing
  protocol call sites. The Docker verification worker stays on the workstation.
- **Deeper scanner coverage**, including more languages, transitive
  dependencies, and deployed protocol or runtime context.

`python -m quantumready export-patch . BASELINE_COMMIT CANDIDATE_COMMIT migration.patch`
exports a Git patch from two reviewed commits. The destination must be a
new file. Use the candidate commit to stage and review your chosen library
and protocol changes.

To generate an ML-KEM-768 source patch, create a Python module consisting of
the line `# quantumready: generate mlkem768-adapter` and a newline. Then run:

```powershell
python -m quantumready generate-patch . mlkem_adapter.py migration.patch
git apply --check migration.patch
```

The generator drafts the adapter in a new patch file and leaves the
repository untouched. The generated adapter uses the
[cryptography ML-KEM API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mlkem/),
which requires cryptography 47 or later and a backend with ML-KEM support.
Select this profile for an explicitly planned key-establishment migration.
Review authenticated key distribution, protocol integration, and key
derivation before applying the patch to an application.

The **Migration review** tab also drafts and downloads patches. In the
browser, the target path identifies the stub for the patch. Use
`git apply --check` in your checkout to confirm that the stub matches.

For unattended verification on the workstation, submit two clean, reviewed
snapshots and start a worker. Keep the snapshot directories unchanged until
the job finishes. The queue stores their paths and the selected image ID.

```powershell
python -m quantumready jobs submit .\baseline .\candidate --image sha256:IMAGE_ID
python -m quantumready jobs work --watch
python -m quantumready jobs status JOB_ID
```

Use a second terminal for status while the worker watches. Results persist in
`reports/jobs.sqlite3`. Workers claim jobs atomically, then run the same
comparison used by the interactive CLI. After a hard process stop, a job may
remain marked as running. Confirm that its worker has stopped before
submitting a replacement.

1. Expand inventory coverage with dependency manifests, scoped symbol resolution, and coverage reporting.
2. Expand the reviewed knowledge corpus and evaluate retrieval and citation support beyond the initial smoke tests.
3. Add migration planning and reviewable patches using established cryptographic libraries.
4. Run functional correctness, interoperability, and performance checks in isolated environments.
5. Add repository relationship graphs and coordinated workflows to the evidence dashboard.

Future readiness reporting should describe migration coverage, implementation compatibility, and documented standards alignment. This project does not implement cryptanalytic attacks or assess the mathematical hardness of cryptographic schemes. The inventory dashboard, Supabase persistence, and initial RAG pipeline are implemented; the migration engine and isolation infrastructure remain planned. Hosted answer generation awaits usable inference credit/access.

Do not execute untrusted repositories or their tests on the host. The planned verification environment must establish isolation before running target code.
