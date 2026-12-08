"""
Department User Dashboard

Purpose:
Provide read-only access to technical documents and the AI
troubleshooting assistant for the authenticated user's department.

Responsibilities:
- Display Types already authorized by the backend.
- Browse the latest document revisions under a selected Type.
- Display document processing status.
- Submit department-scoped troubleshooting questions.
- Display answers and their cited source references.

Security:
The FastAPI backend remains responsible for authorization.
This dashboard does not provide document upload or administration.
"""

import streamlit as st


def render_dashboard(
    api_client,
    available_types,
    type_lookup,
    type_ids,
):
    """
    Render the Department User dashboard.

    Parameters:
        api_client: Configured APIClient instance.
        available_types: Types authorized for the logged-in department.
        type_lookup: Dictionary mapping Type IDs to Type records.
        type_ids: List of authorized Type IDs.
    """

    department_id = st.session_state.get("department_id")
    access_token = st.session_state.get("access_token")

    st.markdown(
        '<div class="section-heading">Department Knowledge Portal</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="section-description">'
        'Browse your department\'s technical documents and ask the AI '
        'assistant evidence-based troubleshooting questions.'
        '</div>',
        unsafe_allow_html=True,
    )

    if not access_token or not department_id:
        st.error(
            "Your authenticated department information is unavailable. "
            "Please sign out and sign in again."
        )
        return

    if "department_user_chat_history" not in st.session_state:
        st.session_state.department_user_chat_history = []

    if not available_types or not type_ids:
        st.info(
            "No active document Types are currently available in your "
            "department. Please contact your Department Admin."
        )
        return

    library_tab, assistant_tab = st.tabs(
        [
            "📚 Technical Document Library",
            "💬 AI Troubleshooting Assistant",
        ]
    )

    
    # ---------------------------------------------------------
    # TECHNICAL DOCUMENT LIBRARY
    # ---------------------------------------------------------

    with library_tab:

        st.subheader("📚 Document Library")

        st.caption(
            "Browse the latest revision of each document available "
            "to your department."
        )

        selected_type_id = st.selectbox(
            "Select a document Type",
            options=type_ids,
            format_func=lambda value: (
                f"{type_lookup[value].get('code', 'TYP')} — "
                f"{type_lookup[value].get('name', 'Unnamed Type')}"
            ),
            key="department_user_library_type",
        )

        selected_type = type_lookup.get(selected_type_id, {})

        if selected_type.get("description"):
            st.caption(selected_type["description"])

        if st.button(
            "↻ Refresh Library",
            key="department_user_refresh_library",
            use_container_width=True,
        ):
            st.rerun()

        try:

            with st.spinner("Loading document library..."):

                library_response = api_client.list_documents(
                    token=access_token,
                    type_id=selected_type_id,
                )

            if not isinstance(library_response, dict):
                raise ValueError(
                    "The document library returned an unexpected response."
                )

            documents = library_response.get("documents")

            if not isinstance(documents, list):
                raise ValueError(
                    "The document library response does not contain "
                    "a valid documents list."
                )

            st.caption(
                f"{len(documents)} document(s) in this Type. "
                "Select a document to inspect its details "
                "and revision history."
            )

            if not documents:

                st.info(
                    "No documents have been uploaded under this Type yet."
                )

            else:

                for index, document in enumerate(documents, start=1):

                    document_title = str(
                        document.get("title")
                        or document.get("original_filename")
                        or "Untitled document"
                    )

                    document_code = str(
                        document.get("document_code", "N/A")
                    )

                    filename = str(
                        document.get("original_filename", "N/A")
                    )

                    revision_number = document.get(
                        "revision_number",
                        "N/A",
                    )

                    processing_status = str(
                        document.get("processing_status", "unknown")
                    ).lower()

                    file_size = document.get("file_size_bytes")

                    if isinstance(file_size, (int, float)):

                        if file_size >= 1024 * 1024:
                            size_display = (
                                f"{file_size / (1024 * 1024):.1f} MB"
                            )
                        else:
                            size_display = f"{file_size / 1024:.1f} KB"

                    else:
                        size_display = "N/A"

                    with st.container(border=True):

                        st.markdown(
                            f"**{index}. {document_title}**"
                        )

                        st.caption(
                            f"{document_code} | "
                            f"{processing_status.capitalize()} | "
                            f"Revision: {revision_number} | "
                            f"File size: {size_display} | "
                            f"File: {filename}"
                        )

                        with st.expander(
                            "Document details and revision history"
                        ):

                            detail_col1, detail_col2 = st.columns(2)

                            with detail_col1:

                                st.markdown("**Document Code**")
                                st.write(document_code)

                                st.markdown("**Processing Status**")
                                st.write(
                                    processing_status.capitalize()
                                )

                            with detail_col2:

                                st.markdown("**Revision**")
                                st.write(revision_number)

                                st.markdown("**File Size**")
                                st.write(size_display)

                            st.markdown("**Original Filename**")
                            st.write(filename)

                            if processing_status == "failed":

                                error_message = document.get(
                                    "error_message"
                                )

                                if error_message:
                                    st.error(str(error_message))

                            revision_history = document.get(
                                "revision_history",
                                document.get("revisions", []),
                            )

                            st.divider()
                            st.markdown("**Revision History**")

                            if isinstance(revision_history, list):

                                if revision_history:

                                    for revision in revision_history:

                                        if not isinstance(revision, dict):
                                            continue

                                        revision_label = revision.get(
                                            "revision_number",
                                            "N/A",
                                        )

                                        revision_status = revision.get(
                                            "processing_status",
                                            "unknown",
                                        )

                                        revision_file = revision.get(
                                            "original_filename",
                                            "N/A",
                                        )

                                        st.write(
                                            f"Revision {revision_label} | "
                                            f"{str(revision_status).capitalize()} | "
                                            f"{revision_file}"
                                        )

                                else:

                                    st.caption(
                                        "No additional revision records "
                                        "were returned by the API."
                                    )

                            else:

                                st.caption(
                                    "Revision history is not included "
                                    "in the current API response."
                                )

        except Exception as exc:

            st.error(
                f"Unable to load the document library: {exc}"
            )

    # ---------------------------------------------------------
    # AI TROUBLESHOOTING ASSISTANT
    # ---------------------------------------------------------

    with assistant_tab:
        st.subheader("Ask the Industrial Troubleshooting Assistant")
        st.caption(
            "Your questions are automatically restricted by the backend "
            "to your authenticated department."
        )

        with st.expander("Search settings", expanded=False):
            chat_type_options = [None] + type_ids
            selected_chat_type_id = st.selectbox(
                "Search within",
                options=chat_type_options,
                format_func=lambda value: (
                    "All Types in my department"
                    if value is None
                    else (
                        f"{type_lookup[value].get('code', 'TYP')} — "
                        f"{type_lookup[value].get('name', 'Unnamed Type')}"
                    )
                ),
                key="department_user_chat_type",
            )

            limit = st.slider(
                "Maximum retrieved passages",
                min_value=1,
                max_value=20,
                value=10,
                key="department_user_chat_limit",
            )

        with st.form("department_user_chat_form", clear_on_submit=True):
            question = st.text_area(
                "Your technical question",
                placeholder=(
                    "Example: What is the recommended operating "
                    "temperature for the furnace?"
                ),
                height=120,
            )

            ask_submitted = st.form_submit_button(
                "Ask AI Assistant",
                type="primary",
                use_container_width=True,
            )

        if ask_submitted:
            if len(question.strip()) < 3:
                st.warning("Please enter a question of at least 3 characters.")
            else:
                try:
                    with st.spinner(
                        "Searching authorized technical documents and "
                        "generating an answer..."
                    ):
                        result = api_client.ask_question(
                            token=access_token,
                            query=question.strip(),
                            department_id=department_id,
                            type_id=selected_chat_type_id or "",
                            limit=limit,
                        )

                    st.session_state.department_user_chat_history.append(
                        result
                    )

                except Exception as exc:
                    st.error(f"Your question could not be processed: {exc}")

        if st.session_state.department_user_chat_history:
            st.divider()
            st.subheader("Conversation")

            for item in reversed(
                st.session_state.department_user_chat_history
            ):
                with st.container(border=True):
                    st.markdown("**Your Question**")
                    st.write(item.get("question", ""))

                    st.markdown("**AI-Generated Answer**")
                    st.write(item.get("answer", ""))

                    st.caption(
                        f"Status: {item.get('status', 'unknown')}  |  "
                        f"Model: {item.get('model_name', 'N/A')}"
                    )

                    sources = item.get("sources") or []
                    if sources:
                        with st.expander(
                            f"📖 Sources and references ({len(sources)})"
                        ):
                            for source in sources:
                                st.markdown(
                                    f"**{source.get('reference_id', 'Source')} — "
                                    f"{source.get('display_name', 'Document')}**"
                                )
                                st.write(
                                    f"File: {source.get('source_filename', 'N/A')}"
                                )
                                st.write(
                                    f"Page: {source.get('page_number', 'N/A')}"
                                )
                                score = source.get("retrieval_score")
                                if score is not None:
                                    st.caption(f"Retrieval score: {score}")
                                st.divider()

            if st.button(
                "Clear conversation",
                key="department_user_clear_chat",
            ):
                st.session_state.department_user_chat_history = []
                st.rerun()
