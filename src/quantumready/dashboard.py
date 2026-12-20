"""Local-only inventory dashboard; no database administrator operations exposed."""

import json
from pathlib import Path

import streamlit as st

from . import cloud
from .config import load_config
from .presentation import filter_findings, findings_csv, summarize, validate_report
from .scanner import inventory
from .rag import answer
from .knowledge import load_corpus


def account_panel():
    with st.sidebar:
        st.header("Workspace")
        st.caption("Local scanning works without an account.")
        connection = st.session_state.get("connection")
        if connection is not None:
            st.success("Signed in")
            st.text(st.session_state.get("email", ""))
            if st.button("Sign out"):
                try:
                    connection.auth.sign_out()
                except Exception:
                    pass
                # Clear local and cloud reports as well as the authenticated client.
                st.session_state.clear()
                st.rerun()
            return
        with st.form("account", clear_on_submit=True):
            action = st.selectbox("Account action", ["Sign in", "Create account"])
            email = st.text_input("Email")
            password = st.text_input("Account password", type="password")
            submitted = st.form_submit_button("Continue")
        if submitted:
            if not email.strip() or not password:
                st.error("Enter your email and account password.")
                return
            try:
                if action == "Create account":
                    cloud.client().auth.sign_up({"email": email.strip(), "password": password})
                    st.success("Signup submitted. Check your email if confirmation is required, then sign in.")
                else:
                    st.session_state.connection = cloud.sign_in(email.strip(), password)
                    st.session_state.email = email.strip()
                    st.rerun()
            except Exception:
                st.error("Account request failed. Check your credentials, email confirmation, and Supabase configuration.")


def report_view(report: dict, prefix: str):
    summary = summarize(report)
    columns = st.columns(4)
    for column, label, value in zip(columns,
                                    ["Python files scanned", "API references", "Files with references", "Scan issues"],
                                    [summary["files_scanned"], summary["references"],
                                     summary["files_with_references"], summary["issues"]]):
        column.metric(label, value)
    if summary["issues"]:
        st.warning("This scan is incomplete. Review the skipped files and errors below.")
    if not summary["files_scanned"]:
        st.info("No Python files were successfully parsed. Check the folder and scan issues.")
    elif not summary["references"]:
        st.info("No supported cryptography API references were found. This does not establish cryptography absence or readiness.")
    st.caption("Counts represent import and call evidence, not unique implementations or a security score.")
    if summary["algorithms"]:
        st.subheader("References by algorithm")
        st.bar_chart([{"Algorithm": key, "References": value} for key, value in summary["algorithms"].items()],
                     x="Algorithm", y="References", color="#48D9BA")
        st.subheader("File and line evidence")
        left, right = st.columns(2)
        algorithms = left.multiselect("Algorithms", list(summary["algorithms"]),
                                      default=list(summary["algorithms"]), key=f"{prefix}_algorithms")
        kinds = sorted({finding["evidence_type"] for finding in report["findings"]})
        evidence = right.multiselect("Evidence types", kinds, default=kinds, key=f"{prefix}_evidence")
        query = st.text_input("Search file paths or symbols", key=f"{prefix}_search")
        filtered = filter_findings(report["findings"], algorithms, evidence, query)
        st.caption(f"Showing {len(filtered)} of {summary['references']} references")
        st.dataframe(filtered, hide_index=True, width="stretch")
        st.download_button("Download filtered evidence (CSV)", findings_csv(filtered),
                           "quantumready-evidence.csv", "text/csv", key=f"{prefix}_csv")
    st.download_button("Download report (JSON)", json.dumps(cloud.prepare_report(report), indent=2),
                       "quantumready-report.json", "application/json", key=f"{prefix}_json")
    with st.expander("Scan issues", expanded=bool(report["issues"])):
        if report["issues"]:
            st.dataframe(report["issues"], hide_index=True, width="stretch")
        else:
            st.write("No parsing or file access issues reported.")
    with st.expander("Coverage and limitations"):
        for limitation in report.get("limitations", []):
            st.write(limitation)


def scan_panel():
    st.subheader("Scan a local repository")
    st.write("Choose a folder on this computer. Source files are parsed locally and are never executed.")
    demo = st.button("Scan bundled example")
    with st.form("scan"):
        path = st.text_input("Repository folder", placeholder="C:\\projects\\my-application")
        submitted = st.form_submit_button("Run scan", type="primary")
    if demo:
        path = str(Path(__file__).resolve().parents[2] / "examples" / "demo_repository")
    if submitted or demo:
        # Never leave an old report visible as though it belongs to a failed scan.
        for key in list(st.session_state):
            if key.startswith("local_"):
                del st.session_state[key]
        if not path.strip():
            st.error("Enter a repository folder.")
        else:
            try:
                with st.spinner("Reading Python source files…"):
                    st.session_state.local_report = inventory(Path(path.strip()))
                    st.session_state.local_name = Path(path.strip()).resolve().name
            except Exception:
                st.error("Could not scan that folder. Check that it exists and is readable.")
    report = st.session_state.get("local_report")
    if report is None:
        st.info("Run a scan to explore API references and export evidence.")
        return
    report_view(report, "local")
    st.divider()
    st.subheader("Save to your workspace")
    if st.session_state.get("connection") is None:
        st.info("Sign in from the sidebar to save this report to Supabase.")
        return
    if st.session_state.get("local_saved_id"):
        st.success(f"Saved scan: {st.session_state.local_saved_id}")
        return
    with st.form("save"):
        name = st.text_input("Repository name", value=st.session_state.get("local_name", "repository"), max_chars=200)
        consent = st.checkbox("Upload this report's relative filenames, symbols, and scan metadata to my Supabase account.")
        save = st.form_submit_button("Save report")
    if save:
        if not consent or not name.strip():
            st.error("Enter a repository name and select the upload checkbox.")
            return
        try:
            st.session_state.local_saved_id = cloud.save_report(st.session_state.connection, name.strip(), report)
            st.session_state.pop("history", None)
            st.rerun()
        except Exception:
            st.error("Save failed. Your local report is still available. Check your session and connection before retrying.")


def history_panel():
    st.subheader("Saved scans")
    if st.session_state.get("connection") is None:
        st.info("Sign in to view your saved reports.")
        return
    if st.button("Refresh saved scans") or "history" not in st.session_state:
        st.session_state.pop("selected_cloud_report", None)
        try:
            st.session_state.history = cloud.list_scans(st.session_state.connection)
        except Exception:
            st.session_state.pop("history", None)
            st.error("Could not load saved scans. Check your session and connection.")
            return
    history = st.session_state.get("history", [])
    if not history:
        st.info("No saved scans yet. Run a local scan and save its report.")
        return
    st.caption("Showing your latest 50 saved scans.")
    st.dataframe(history, hide_index=True, width="stretch")
    labels = {row["id"]: f"{row['created_at']} · {row['finding_count']} references · {row['id']}" for row in history}
    selected = st.selectbox("Saved scan", list(labels), format_func=labels.get)
    if st.button("Open report"):
        st.session_state.pop("selected_cloud_report", None)
        try:
            rows = cloud.get_scan(st.session_state.connection, selected)
            if not rows:
                st.warning("Report unavailable for this account.")
            else:
                validate_report(rows[0]["report"])
                st.session_state.selected_cloud_report = (selected, rows[0]["report"])
        except Exception:
            st.error("Could not open this report. It may be unavailable or use an unsupported format.")
    saved = st.session_state.get("selected_cloud_report")
    if saved and saved[0] == selected:
        report_view(saved[1], f"cloud_{saved[0]}")


def knowledge_panel():
    st.subheader("Standards knowledge assistant")
    corpus = load_corpus()
    st.caption(f"Corpus {corpus['version']} · {len(corpus['sources'])} official sources · reviewed summaries")
    st.write("Ask about standards roles, migration inventories, or interoperability planning.")
    st.caption("Examples: Which standard defines ML-KEM? How should an inventory support migration planning?")
    with st.form("knowledge_question"):
        question = st.text_area("Your standards question", max_chars=1500,
                                placeholder="What is the difference between ML-KEM and ML-DSA?")
        use_model = st.toggle("Generate an answer with Hugging Face", value=True)
        st.caption("Generation sends your question and retrieved public summaries to Hugging Face and its inference provider. "
                   "It may use account credits. Repository files and scan reports are not included. "
                   "Turn generation off for local retrieval only.")
        submitted = st.form_submit_button("Ask knowledge assistant", type="primary")
    if submitted:
        st.session_state.pop("rag_result", None)
        if not question.strip():
            st.error("Enter a standards or migration-planning question.")
        else:
            try:
                with st.spinner("Retrieving evidence and preparing the response…"):
                    st.session_state.rag_result = answer(question, use_model=use_model)
            except Exception:
                st.error("Could not prepare the response. Check the local knowledge files and configuration.")
    result = st.session_state.get("rag_result")
    if result is None:
        return
    st.caption(f"Result mode: {result['mode'].replace('_', ' ')}")
    st.info(result["notice"])
    citations = {source["citation_id"]: source for source in result["sources"]}
    for paragraph in result["paragraphs"]:
        st.text(paragraph["text"])
        for citation_id in paragraph["source_ids"]:
            source = citations[citation_id]
            st.markdown(f"[{citation_id}: {source['title']}]({source['url']})")
    if result["sources"]:
        st.subheader("Retrieved evidence")
        for source in result["sources"]:
            with st.expander(f"{source['citation_id']} · {source['title']} · {source['section']}"):
                st.write(source["text"])
                st.link_button("Open official publication page", source["url"])
                st.caption(f"Reviewed {source['reviewed_at']} · {source['status']} · BM25 score {source['score']}")
                st.caption("Passage checksum: " + source["text_sha256"])
        st.caption("Retrieval scores rank keyword matches; they are not confidence or security ratings.")
    st.download_button("Download answer and citations", json.dumps(result, indent=2),
                       "quantumready-knowledge-answer.json", "application/json", key="rag_download")


def main():
    st.set_page_config(page_title="QuantumReady AI", page_icon="🔎", layout="wide")
    load_config(Path(".env"))
    st.title("QuantumReady AI")
    st.caption("CRYPTOGRAPHY INVENTORY • EVIDENCE • MIGRATION WORKSPACE")
    st.write("Discover cryptography references and build a traceable inventory for migration planning.")
    account_panel()
    scan_tab, history_tab, knowledge_tab = st.tabs(["Local inventory", "Saved scans", "Knowledge assistant"])
    with scan_tab:
        scan_panel()
    with history_tab:
        history_panel()
    with knowledge_tab:
        knowledge_panel()


if __name__ == "__main__":
    main()
