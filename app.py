"""
Requirements Extraction Tool - Streamlit Application (FIXED)

FIXES APPLIED:
1. Proper ID handling - let Supabase generate UUIDs
2. Unique document naming to prevent duplicate issues
3. Better error handling and logging
4. Session state cleanup after extraction
5. Fixed st.experimental_rerun() deprecation
6. FIXED: Removed nested columns (Streamlit limitation)
"""

import os
import tempfile
import uuid
from typing import List

import streamlit as st
from dotenv import load_dotenv

# Local imports
from src.ingest import ingest_uploaded_file
from src.gemini_client import GeminiClient
from src.supabase_client import SupabaseClient
from src.schemas import Requirement
from src.exporter import export_to_csv, export_to_docx, create_export_dataframe

# -------------------------------------------------------------------
# INITIAL SETUP
# -------------------------------------------------------------------
load_dotenv()

st.set_page_config(
    page_title="Requirements Extraction Tool",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Session defaults
DEFAULT_SESSION = {
    "requirements": [],
    "ingested_docs": [],
    "selected_req_id": None,
    "page": "Upload & Extract",
    "last_extraction_docs": []
}

for k, v in DEFAULT_SESSION.items():
    st.session_state.setdefault(k, v)

# Initialize clients
if "gemini_client" not in st.session_state:
    try:
        st.session_state.gemini_client = GeminiClient()
    except ValueError as e:
        st.error(f"Gemini initialization error: {e}")
        st.stop()

if "supabase_client" not in st.session_state:
    try:
        st.session_state.supabase_client = SupabaseClient()
    except ValueError as e:
        st.error(f"Supabase initialization error: {e}")
        st.stop()

# -------------------------------------------------------------------
# Helper Functions
# -------------------------------------------------------------------

def load_requirements_from_db():
    """Load all requirements into session state."""
    try:
        st.session_state.requirements = st.session_state.supabase_client.get_all_requirements()
    except Exception as e:
        st.error(f"Failed to load requirements: {e}")
        st.session_state.requirements = []

def safe_update_and_reload(req_id: str, updates: dict):
    """Update a requirement and reload all requirements."""
    st.session_state.supabase_client.update_requirement(req_id, updates)
    load_requirements_from_db()

# -------------------------------------------------------------------
# UI: Pages
# -------------------------------------------------------------------

def main():
    st.title("📋 Requirements Extraction Tool")
    st.write("Extract, manage, rewrite, and export requirements from PDF/DOCX files.")

    # Sidebar
    with st.sidebar:
        st.header("Navigation")
        st.session_state.page = st.radio(
            "Choose a page:",
            ["Upload & Extract", "View Requirements", "Export", "Statistics"],
            index=["Upload & Extract", "View Requirements", "Export", "Statistics"].index(
                st.session_state.page
            ),
        )
        st.divider()

        # Live stats
        try:
            stats = st.session_state.supabase_client.get_statistics()
            st.metric("Total Requirements", stats.get("total_requirements", 0))
            st.metric("Documents", stats.get("total_documents", 0))
            st.metric("SMART Formatted", stats.get("smart_formatted", 0))
            st.metric("EARS Formatted", stats.get("ears_formatted", 0))
        except Exception:
            st.info("Statistics unavailable")

    # Route pages
    page = st.session_state.page
    if page == "Upload & Extract":
        upload_and_extract_page()
    elif page == "View Requirements":
        view_requirements_page()
    elif page == "Export":
        export_page()
    elif page == "Statistics":
        statistics_page()

# ------------------- Page: Upload & Extract -------------------

def upload_and_extract_page():
    st.header("📤 Upload & Extract Requirements")

    uploaded_files = st.file_uploader(
        "Upload PDF or DOCX files",
        type=["pdf", "docx"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        st.success(f"{len(uploaded_files)} file(s) uploaded successfully.")
        for f in uploaded_files:
            st.write(f"- **{f.name}** ({f.size / 1024:.1f} KB)")

        if st.button("🔍 Extract Requirements", type="primary"):
            extract_requirements(uploaded_files)

def extract_requirements(uploaded_files: List):
    """FIXED: Better error handling and document tracking."""
    progress_main = st.progress(0)
    status_text = st.empty()
    total_extracted = 0
    extracted_docs = []

    # Clear previous extraction tracking
    st.session_state.last_extraction_docs = []

    for i, uploaded_file in enumerate(uploaded_files):
        status_text.text(f"Processing {uploaded_file.name}...")

        try:
            with st.spinner(f"Ingesting {uploaded_file.name}"):
                doc = ingest_uploaded_file(uploaded_file)
                
                # Create truly unique document name with timestamp
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                unique_doc_name = f"{doc.filename}_{timestamp}_{uuid.uuid4().hex[:6]}"
                doc.filename = unique_doc_name
                st.session_state.ingested_docs.append(doc)
                extracted_docs.append(unique_doc_name)

            page_prog = st.progress(0)
            page_status = st.empty()

            for p_idx, page in enumerate(doc.pages):
                page_status.text(f"Extracting page {page.page_number}...")
                
                try:
                    result = st.session_state.gemini_client.extract_requirements(page.text, doc.filename)

                    if result.errors:
                        st.warning(f"Page {page.page_number}: {', '.join(result.errors)}")
                    
                    for extracted_req in result.requirements:
                        req = Requirement(
                            source_doc=doc.filename,
                            page=page.page_number,
                            raw_text=extracted_req.raw,
                            extracted_text=extracted_req.requirement,
                            is_complex=extracted_req.is_complex,
                            references=[r.dict() for r in extracted_req.references],
                            metadata={"confidence": extracted_req.confidence},
                            format_smart=None,
                            format_ears=None,
                        )
                        
                        inserted = st.session_state.supabase_client.insert_requirement(req)
                        if inserted:
                            total_extracted += 1
                        else:
                            st.error(f"Failed to insert requirement from page {page.page_number}")
                
                except Exception as e:
                    st.error(f"Error extracting from page {page.page_number}: {e}")
                    continue

                page_prog.progress((p_idx + 1) / len(doc.pages))

            page_status.success(f"✓ Completed {uploaded_file.name}")

        except Exception as e:
            st.error(f"Error processing {uploaded_file.name}: {e}")
            import traceback
            with st.expander("Show Error Details"):
                st.code(traceback.format_exc())

        progress_main.progress((i + 1) / len(uploaded_files))

    status_text.success("✅ Extraction complete!")
    
    st.session_state.last_extraction_docs = extracted_docs
    
    if total_extracted > 0:
        st.success(f"🎉 Extracted **{total_extracted}** requirements from **{len(extracted_docs)}** document(s).")
        
        with st.expander("📄 Extracted Documents"):
            for doc_name in extracted_docs:
                st.write(f"- {doc_name}")
        
        load_requirements_from_db()

        if st.button("View Extracted Requirements"):
            st.session_state.page = "View Requirements"
            st.rerun()
    else:
        st.warning("No requirements were extracted. Check your documents and try again.")

# ------------------- Page: View & Edit -------------------

def view_requirements_page():
    st.header("📝 View & Edit Requirements")

    load_requirements_from_db()
    if not st.session_state.requirements:
        st.info("No requirements found. Upload documents first.")
        return

    # Better document filter with recent uploads highlighted
    documents = sorted({r.source_doc for r in st.session_state.requirements}, reverse=True)
    
    if st.session_state.last_extraction_docs:
        st.info(f"🆕 Recently extracted: {len(st.session_state.last_extraction_docs)} document(s)")
    
    selected_doc = st.selectbox("Filter by document:", ["All"] + documents)
    
    if selected_doc == "All":
        filtered = st.session_state.requirements
    else:
        filtered = [r for r in st.session_state.requirements if r.source_doc == selected_doc]

    st.write(f"Showing **{len(filtered)}** requirement(s).")

    if not filtered:
        st.warning("No requirements match the selected filter.")
        return

    # Two-column layout
    left_col, right_col = st.columns([1, 2])
    
    with left_col:
        st.subheader("Requirements")
        req_titles = [f"{idx+1}. {r.extracted_text[:60]}..." for idx, r in enumerate(filtered)]
        
        if req_titles:
            sel_index = st.radio(
                "Select requirement:", 
                list(range(len(filtered))),
                format_func=lambda i: req_titles[i]
            )
            selected_requirement = filtered[sel_index]
        else:
            st.info("No requirements to display")
            return

    with right_col:
        display_requirement_panel(selected_requirement)

def display_requirement_panel(req: Requirement):
    """FIXED: No nested columns - use sequential layout instead."""
    st.subheader("Selected Requirement")

    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**Source:** {req.source_doc}")
    col2.markdown(f"**Page:** {req.page}")
    col3.markdown(f"**Complex:** {'✓' if req.is_complex else '✗'}")

    st.divider()

    st.markdown("#### 📄 Original Text")
    st.text_area("", req.raw_text, height=120, disabled=True, key=f"raw_{req.id}")

    st.divider()

    st.markdown("#### Extracted Requirement")
    new_text = st.text_area(
        "Edit extracted text:", 
        req.extracted_text, 
        key=f"edit_{req.id}"
    )

    # FIXED: Use single row of buttons instead of nested columns
    st.markdown("##### Actions")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("💾 Save", key=f"save_{req.id}"):
            safe_update_and_reload(req.id, {"extracted_text": new_text})
            st.success("Saved!")
            st.rerun()
    
    with col2:
        if st.button("📐 SMART", key=f"smart_{req.id}"):
            with st.spinner("Rewriting..."):
                try:
                    smart = st.session_state.gemini_client.rewrite_requirement(new_text, "SMART")
                    safe_update_and_reload(req.id, {"format_smart": smart})
                    st.success("SMART saved")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
    
    with col3:
        if st.button("📝 EARS", key=f"ears_{req.id}"):
            with st.spinner("Rewriting..."):
                try:
                    ears = st.session_state.gemini_client.rewrite_requirement(new_text, "EARS")
                    safe_update_and_reload(req.id, {"format_ears": ears})
                    st.success("EARS saved")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
    
    with col4:
        if st.button("🔄 Reset", key=f"reset_{req.id}"):
            safe_update_and_reload(req.id, {"format_smart": None, "format_ears": None})
            st.success("Reset")
            st.rerun()

    # Display formatted versions
    if req.format_smart:
        st.divider()
        st.markdown("**SMART Format:**")
        st.info(req.format_smart)

    if req.format_ears:
        st.divider()
        st.markdown("**EARS Format:**")
        st.info(req.format_ears)

    # Display references
    if req.references:
        st.divider()
        st.markdown("#### 📚 References")
        for ref in req.references:
            doc_name = ref.get("document", "Unknown")
            sec = f" - Section {ref['section']}" if ref.get("section") else ""
            st.write(f"• {doc_name}{sec}")

    # Delete button
    st.divider()
    if st.button("🗑️ Delete Requirement", key=f"delete_{req.id}", type="secondary"):
        if st.session_state.supabase_client.delete_requirement(req.id):
            st.success("Requirement deleted")
            load_requirements_from_db()
            st.rerun()
        else:
            st.error("Failed to delete requirement")

# ------------------- Page: Export -------------------

def export_page():
    st.header("📥 Export Requirements")

    load_requirements_from_db()
    if not st.session_state.requirements:
        st.info("No requirements to export.")
        return

    docs = sorted({r.source_doc for r in st.session_state.requirements})
    selected_docs = st.multiselect("Select documents:", docs, default=docs)
    filtered_reqs = [r for r in st.session_state.requirements if r.source_doc in selected_docs]

    st.write(f"Exporting **{len(filtered_reqs)}** requirements.")
    
    if filtered_reqs:
        df = create_export_dataframe(filtered_reqs)
        st.dataframe(df, use_container_width=True)

        st.divider()
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("📄 Export to CSV", type="primary"):
                with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as tmp:
                    if export_to_csv(filtered_reqs, tmp.name):
                        with open(tmp.name, "rb") as f:
                            st.download_button(
                                "⬇ Download CSV", 
                                f, 
                                "requirements_export.csv", 
                                "text/csv"
                            )
                    else:
                        st.error("Export failed")
        
        with col2:
            if st.button("📝 Export to DOCX", type="primary"):
                with tempfile.NamedTemporaryFile(mode="wb", suffix=".docx", delete=False) as tmp:
                    if export_to_docx(filtered_reqs, tmp.name):
                        with open(tmp.name, "rb") as f:
                            st.download_button(
                                "⬇ Download DOCX",
                                f,
                                "requirements_export.docx",
                                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            )
                    else:
                        st.error("Export failed")

# ------------------- Page: Statistics -------------------

def statistics_page():
    st.header("📊 Statistics & Analytics")

    load_requirements_from_db()
    if not st.session_state.requirements:
        st.info("No data available.")
        return

    stats = st.session_state.supabase_client.get_statistics()
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Requirements", stats.get("total_requirements", 0))
    col2.metric("Documents Processed", stats.get("total_documents", 0))
    col3.metric("Complex Requirements", stats.get("complex_requirements", 0))
    
    total = stats.get("total_requirements", 0)
    smart_pct = (stats.get("smart_formatted", 0) / total * 100) if total else 0
    col4.metric("SMART Coverage", f"{smart_pct:.1f}%")

    st.divider()
    st.subheader("Requirements Breakdown by Document")
    
    doc_stats = {}
    for r in st.session_state.requirements:
        d = doc_stats.setdefault(r.source_doc, {"total": 0, "complex": 0, "smart": 0, "ears": 0})
        d["total"] += 1
        d["complex"] += 1 if r.is_complex else 0
        d["smart"] += 1 if r.format_smart else 0
        d["ears"] += 1 if r.format_ears else 0

    for doc, info in doc_stats.items():
        st.markdown(f"📄 **{doc}**")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total", info["total"])
        c2.metric("Complex", info["complex"])
        c3.metric("SMART", info["smart"])
        c4.metric("EARS", info["ears"])
        st.divider()

# ------------------- Run App -------------------

if __name__ == "__main__":
    main()