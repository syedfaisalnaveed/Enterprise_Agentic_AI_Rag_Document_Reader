"""
Department Admin Dashboard

Purpose:
Provide the Department Admin interface for PDF document management,
Type creation, user management, and AI-powered industrial troubleshooting.

This module contains the Department Admin dashboard.
Authentication, session management, role detection, and shared styling
remain in web_app_ui/main.py.
"""

import html
import time

import streamlit as st


def render_dashboard(
    api_client,
    available_types,
    type_lookup,
    type_ids,
):
    """
    Render the Department Admin dashboard.

    Parameters:
        api_client: Configured APIClient instance.
        available_types: Types authorized for the logged-in department.
        type_lookup: Dictionary mapping Type IDs to Type records.
        type_ids: List of available Type IDs.
    """

    # Track the selected tab so actions that trigger a rerun return
    # the Department Admin to the tab where the action was performed.
    upload_tab, chat_tab, type_tab, users_tab = st.tabs(
        [
            "📁 Document Management",
            "💬 AI Troubleshooting",
            "⚙️ Type Creation",
            "👥 Users Management",
        ],
        key="department_admin_dashboard_tabs",
        on_change="rerun",
    )

    # -----------------------------------------------------
    # Document Management
    # -----------------------------------------------------

    with upload_tab:

        # =================================================
        # TYPE SELECTION AND DOCUMENT MANAGEMENT
        # =================================================

        if not available_types:

            st.info(
                "No active document Types are currently available. "
                "Create your first Type using the form above. "
                "Document upload will become available after creation."
            )

        else:

            selected_upload_type_id = st.selectbox(
                "Document Type",
                options=type_ids,
                format_func=lambda value: (
                    f"{type_lookup[value]['code']} — "
                    f"{type_lookup[value]['name']}"
                ),
                key="upload_type",
            )

            selected_type = type_lookup[
                selected_upload_type_id
            ]

            if selected_type.get("description"):

                st.caption(
                    selected_type["description"]
                )

            # Upload is LEFT (60%).
            # Document Library is RIGHT (40%).

            upload_column, library_column = st.columns(
                [6, 4],
                gap="large",
            )

            # =================================================
            # LEFT PANEL: UPLOAD DOCUMENTS
            # =================================================

            with upload_column:

                with st.container(border=True):

                    st.subheader(
                        "📤 Upload Documents"
                    )

                    st.caption(
                        "Add new PDF documents or upload a new revision."
                    )

                    uploaded_files = st.file_uploader(
                        "Select PDF documents",
                        type=["pdf"],
                        accept_multiple_files=True,
                        key="document_uploader",
                    )

                    if uploaded_files:

                        st.info(
                            f"{len(uploaded_files)} PDF file(s) selected."
                        )

                        with st.container(border=True):

                            st.markdown(
                                "**Selected documents**"
                            )

                            for uploaded_file in uploaded_files:

                                st.write(
                                    f"📄 {uploaded_file.name}"
                                )

                    upload_clicked = st.button(
                        "Upload selected documents",
                        type="primary",
                        use_container_width=True,
                        disabled=not uploaded_files,
                        key="upload_documents_button",
                    )

                    if upload_clicked:

                        progress = st.progress(0)

                        results = []

                        for index, uploaded_file in enumerate(
                            uploaded_files
                        ):

                            try:

                                with st.spinner(
                                    f"Uploading {uploaded_file.name}..."
                                ):

                                    result = api_client.upload_document(
                                        token=st.session_state.access_token,
                                        file_name=uploaded_file.name,
                                        file_bytes=uploaded_file.getvalue(),
                                        type_id=selected_upload_type_id,
                                        title=uploaded_file.name,
                                    )

                                revision_id = result.get(
                                    "revision_id"
                                )

                                current_status = result.get(
                                    "processing_status",
                                    "pending",
                                )

                                status_check_error = None

                                processing_message = st.empty()

                                if current_status in (
                                    "pending",
                                    "processing",
                                ):

                                    processing_message.info(
                                        f"⚙️ Processing {uploaded_file.name}... "
                                        "Please wait."
                                    )

                                    start_time = time.monotonic()

                                    maximum_wait = 300

                                    try:

                                        while current_status in (
                                            "pending",
                                            "processing",
                                        ):

                                            if (
                                                time.monotonic() - start_time
                                                >= maximum_wait
                                            ):
                                                break

                                            time.sleep(2)

                                            if not revision_id:

                                                status_check_error = (
                                                    "Upload response did not "
                                                    "include a revision ID."
                                                )

                                                break

                                            status_response = (
                                                api_client.get_document_status(
                                                    token=st.session_state.access_token,
                                                    revision_id=revision_id,
                                                )
                                            )

                                            current_status = (
                                                status_response.get(
                                                    "processing_status",
                                                    current_status,
                                                )
                                            )

                                    except Exception as exc:

                                        # Keep upload success separate from
                                        # a later processing-status lookup error.
                                        status_check_error = str(exc)

                                processing_message.empty()

                                results.append({
                                    "file": uploaded_file.name,
                                    "success": True,
                                    "response": result,
                                    "processing_status": current_status,
                                    "status_check_error": status_check_error,
                                })

                            except Exception as exc:

                                results.append({
                                    "file": uploaded_file.name,
                                    "success": False,
                                    "error": str(exc),
                                })

                            progress.progress(
                                (index + 1) / len(uploaded_files)
                            )

                        progress.empty()

                        st.divider()

                        st.subheader(
                            "Upload Results"
                        )

                        successful = 0
                        failed = 0

                        for item in results:

                            if item["success"]:

                                successful += 1

                                response = item["response"]

                                final_status = item[
                                    "processing_status"
                                ]

                                if final_status == "completed":

                                    st.success(
                                        f"✅ {item['file']} | "
                                        f"Document: "
                                        f"{response.get('document_code', 'N/A')} | "
                                        "Processing completed."
                                    )

                                elif final_status == "failed":

                                    st.error(
                                        f"❌ {item['file']} | "
                                        "Document processing failed."
                                    )

                                elif item.get("status_check_error"):

                                    st.warning(
                                        f"{item['file']} was uploaded successfully, "
                                        "but its latest processing status could "
                                        "not be retrieved."
                                    )

                                    st.caption(
                                        "Status check error: "
                                        f"{item['status_check_error']}"
                                    )

                                else:

                                    st.warning(
                                        f"⏳ {item['file']} | "
                                        f"Document: "
                                        f"{response.get('document_code', 'N/A')} | "
                                        "Processing is still in progress."
                                    )

                                st.caption(
                                    response.get(
                                        "message",
                                        "Upload accepted.",
                                    )
                                )

                            else:

                                failed += 1

                                st.error(
                                    f"{item['file']} — {item['error']}"
                                )

                        summary_col1, summary_col2 = st.columns(2)

                        with summary_col1:

                            st.metric(
                                "Successful uploads",
                                successful,
                            )

                        with summary_col2:

                            st.metric(
                                "Failed uploads",
                                failed,
                            )

                        if successful:

                            st.info(
                                "Upload requests have been processed. "
                                "The Document Library on the right will "
                                "retrieve the latest records below."
                            )

            
            # =================================================
            # RIGHT PANEL: DOCUMENT LIBRARY
            # =================================================

            with library_column:

                with st.container(border=True):

                    st.subheader("📚 Document Library")

                    st.caption(
                        "Select a document to inspect its details "
                        "and revision history."
                    )

                    if st.button(
                        "↻ Refresh Library",
                        use_container_width=True,
                        key="refresh_document_library",
                    ):
                        st.rerun()

                    try:

                        with st.spinner("Loading document library..."):

                            if not hasattr(api_client, "list_documents"):

                                raise AttributeError(
                                    "APIClient.list_documents() is not defined."
                                )

                            library_response = api_client.list_documents(
                                token=st.session_state.access_token,
                                type_id=selected_upload_type_id,
                            )

                        if not isinstance(library_response, dict):
                            raise ValueError(
                                "Unexpected response format from the "
                                "document library endpoint."
                            )

                        documents = library_response.get("documents")

                        if not isinstance(documents, list):
                            raise ValueError(
                                "The document library response does not "
                                "contain a valid documents list."
                            )

                        st.subheader("Document Library")

                        st.caption(
                            f"{len(documents)} document(s) in this Type. "
                            "Select a document to inspect its details "
                            "and revision history."
                        )

                        if documents:

                            for index, document in enumerate(documents, start=1):

                                document_title = str(
                                    document.get("title")
                                    or document.get("original_filename")
                                    or "Untitled document"
                                )

                                document_code = str(
                                    document.get("document_code", "N/A")
                                )

                                original_filename = str(
                                    document.get("original_filename", "N/A")
                                )

                                revision_number = document.get(
                                    "revision_number",
                                    "N/A",
                                )

                                processing_status = str(
                                    document.get(
                                        "processing_status",
                                        "unknown",
                                    )
                                ).lower()

                                file_size = document.get("file_size_bytes")

                                if isinstance(file_size, (int, float)):

                                    if file_size >= 1024 * 1024:
                                        file_size_display = (
                                            f"{file_size / (1024 * 1024):.1f} MB"
                                        )
                                    else:
                                        file_size_display = (
                                            f"{file_size / 1024:.1f} KB"
                                        )

                                else:
                                    file_size_display = "N/A"

                                safe_title = html.escape(document_title)
                                safe_code = html.escape(document_code)
                                safe_filename = html.escape(original_filename)
                                safe_status = html.escape(
                                    processing_status.capitalize()
                                )

                                with st.container(border=True):

                                    render_html(
                                        f"""
                                        <div class="library-document-title">
                                            {index}. {safe_title}
                                        </div>
                                        """
                                    )

                                    st.caption(
                                        f"{safe_code} | "
                                        f"{safe_status} | "
                                        f"Revision: {revision_number} | "
                                        f"File size: {file_size_display} | "
                                        f"File: {safe_filename}"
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
                                            st.write(file_size_display)

                                        st.markdown("**Original Filename**")
                                        st.write(original_filename)

                                        if processing_status == "failed":

                                            error_message = document.get(
                                                "error_message"
                                            )

                                            if error_message:
                                                st.error(str(error_message))

                                        # Display revision history if the
                                        # backend includes it in the response.
                                        revision_history = document.get(
                                            "revision_history",
                                            document.get("revisions", []),
                                        )

                                        if isinstance(revision_history, list):

                                            st.divider()
                                            st.markdown("**Revision History**")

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

                        else:

                            st.info(
                                "No documents are currently available "
                                "under this Type."
                            )

                    except Exception as exc:

                        st.error(
                            f"Unable to load the document library: {exc}"
                        )

                        st.caption(
                            "The library requires the backend endpoint "
                            "/api/v1/documents/by-type/{type_id} and the "
                            "list_documents() method in api_client.py."
                        )

    # -----------------------------------------------------
    # Type Creation and Management
    # -----------------------------------------------------

    with type_tab:

        st.subheader("⚙️ Type Management")

        st.caption(
            "Create and maintain document Types within your assigned "
            "department. You can rename Types, update descriptions, "
            "and activate or deactivate them."
        )

        department_id = st.session_state.get("department_id")
        access_token = st.session_state.get("access_token")

        if not department_id or not access_token:

            st.error(
                "Your authenticated department or session information "
                "is missing. Please log in again."
            )

        else:

            # -------------------------------------------------
            # CREATE TYPE
            # -------------------------------------------------

            with st.container(border=True):

                st.subheader("➕ Create New Type")

                with st.form(
                    "department_admin_create_type_form",
                    clear_on_submit=True,
                ):

                    new_type_name = st.text_input(
                        "Type Name",
                        placeholder="Example: CNC Machine 01",
                        max_chars=200,
                    )

                    new_type_description = st.text_area(
                        "Description (Optional)",
                        placeholder=(
                            "Enter a short description of this machine "
                            "or document-bearing entity."
                        ),
                        max_chars=500,
                        height=80,
                    )

                    create_type_submitted = st.form_submit_button(
                        "Create Type",
                        type="primary",
                        use_container_width=True,
                    )

                if create_type_submitted:

                    cleaned_name = new_type_name.strip()
                    cleaned_description = new_type_description.strip()

                    if len(cleaned_name) < 2:

                        st.warning(
                            "Type Name must contain at least 2 characters."
                        )

                    else:

                        try:

                            with st.spinner("Creating document Type..."):

                                result = api_client.create_type(
                                    token=access_token,
                                    department_id=department_id,
                                    name=cleaned_name,
                                    description=cleaned_description,
                                )

                            created_code = result.get("code", "New Type")
                            created_name = result.get("name", cleaned_name)

                            st.session_state.type_feedback_action = "create"
                            st.session_state.type_feedback_message = (
                                f"Type {created_code} — {created_name} "
                                "was created successfully."
                            )

                            st.rerun()

                        except Exception as exc:

                            st.error(f"Unable to create Type: {exc}")

                _show_type_feedback("create")

            # -------------------------------------------------
            # EXISTING TYPES: EDIT AND ACTIVATE/DEACTIVATE
            # -------------------------------------------------

            st.divider()
            st.subheader("Manage Existing Types")

            try:

                with st.spinner("Loading Types for your department..."):

                    type_response = api_client.list_types(
                        token=access_token,
                        department_id=department_id,
                        include_inactive=True,
                    )

                if isinstance(type_response, list):
                    managed_types = type_response
                elif isinstance(type_response, dict):
                    managed_types = type_response.get(
                        "types",
                        type_response.get("items", []),
                    )
                else:
                    managed_types = []

                if not isinstance(managed_types, list):
                    raise ValueError(
                        "The Type lookup returned an unexpected response format."
                    )

                managed_types = [
                    item for item in managed_types
                    if isinstance(item, dict) and item.get("id")
                ]

                if not managed_types:

                    st.info(
                        "No Types have been created in your department yet."
                    )

                else:

                    active_count = sum(
                        1 for item in managed_types
                        if item.get("is_active", True)
                    )
                    inactive_count = len(managed_types) - active_count

                    metric_col1, metric_col2, metric_col3 = st.columns(3)

                    with metric_col1:
                        st.metric("Total Types", len(managed_types))

                    with metric_col2:
                        st.metric("Active Types", active_count)

                    with metric_col3:
                        st.metric("Inactive Types", inactive_count)

                    st.caption(
                        "Select a Type to update its details or change "
                        "its activation status."
                    )

                    managed_type_lookup = {
                        item["id"]: item for item in managed_types
                    }
                    managed_type_ids = list(managed_type_lookup.keys())

                    selected_manage_type_id = st.selectbox(
                        "Select Type to Manage",
                        options=managed_type_ids,
                        format_func=lambda value: (
                            f"{managed_type_lookup[value].get('code', 'TYP')} — "
                            f"{managed_type_lookup[value].get('name', 'Unnamed Type')} "
                            f"({'Active' if managed_type_lookup[value].get('is_active', True) else 'Inactive'})"
                        ),
                        key="department_admin_manage_type",
                    )

                    selected_manage_type = managed_type_lookup[
                        selected_manage_type_id
                    ]
                    selected_is_active = selected_manage_type.get(
                        "is_active",
                        True,
                    )

                    with st.container(border=True):

                        st.markdown(
                            f"**{selected_manage_type.get('code', 'Type')}**"
                        )

                        with st.form("department_admin_update_type_form"):

                            updated_type_name = st.text_input(
                                "Type Name",
                                value=selected_manage_type.get("name", ""),
                                max_chars=200,
                            )

                            updated_type_description = st.text_area(
                                "Description (Optional)",
                                value=selected_manage_type.get("description") or "",
                                max_chars=500,
                                height=90,
                            )

                            update_type_submitted = st.form_submit_button(
                                "Save Type Changes",
                                type="primary",
                                use_container_width=True,
                            )

                        if update_type_submitted:

                            cleaned_name = updated_type_name.strip()

                            if len(cleaned_name) < 2:

                                st.warning(
                                    "Type Name must contain at least 2 characters."
                                )

                            else:

                                try:

                                    with st.spinner("Updating Type..."):

                                        api_client.update_type(
                                            token=access_token,
                                            type_id=selected_manage_type_id,
                                            name=cleaned_name,
                                            description=updated_type_description,
                                        )

                                    st.session_state.type_feedback_action = "update"
                                    st.session_state.type_feedback_message = (
                                        f"Type {selected_manage_type.get('code', '')} "
                                        "was updated successfully."
                                    )
                                    st.rerun()

                                except Exception as exc:

                                    st.error(f"Unable to update Type: {exc}")

                        _show_type_feedback("update")

                        st.divider()

                        if selected_is_active:

                            st.caption(
                                "This Type is active and available for "
                                "document uploads and AI searches."
                            )

                            if st.button(
                                "Deactivate Type",
                                key="department_admin_deactivate_type",
                                use_container_width=True,
                            ):

                                try:

                                    with st.spinner("Deactivating Type..."):

                                        api_client.update_type(
                                            token=access_token,
                                            type_id=selected_manage_type_id,
                                            is_active=False,
                                        )

                                    st.session_state.type_feedback_action = "deactivate"
                                    st.session_state.type_feedback_message = (
                                        f"Type {selected_manage_type.get('code', '')} "
                                        "was deactivated."
                                    )
                                    st.rerun()

                                except Exception as exc:

                                    st.error(f"Unable to deactivate Type: {exc}")

                        else:

                            st.warning(
                                "This Type is inactive. It is not available "
                                "for new document uploads or ordinary user searches."
                            )

                            if st.button(
                                "Activate Type",
                                type="primary",
                                key="department_admin_activate_type",
                                use_container_width=True,
                            ):

                                try:

                                    with st.spinner("Activating Type..."):

                                        api_client.update_type(
                                            token=access_token,
                                            type_id=selected_manage_type_id,
                                            is_active=True,
                                        )

                                    st.session_state.type_feedback_action = "activate"
                                    st.session_state.type_feedback_message = (
                                        f"Type {selected_manage_type.get('code', '')} "
                                        "was activated."
                                    )
                                    st.rerun()

                                except Exception as exc:

                                    st.error(f"Unable to activate Type: {exc}")

                        # Activation changes the selected Type's status, so
                        # render either operation's feedback after the status
                        # action area on the rerun.
                        _show_type_feedback("deactivate")
                        _show_type_feedback("activate")

            except Exception as exc:

                st.error(f"Unable to load or manage Types: {exc}")

    # -----------------------------------------------------
    # Users Management
    # -----------------------------------------------------

    with users_tab:

        st.subheader("👥 Users Management")

        st.caption(
            "Create and manage Department User accounts within your "
            "assigned department. You cannot manage users in other "
            "departments or create administrator accounts."
        )

        department_id = st.session_state.get("department_id")
        access_token = st.session_state.get("access_token")

        if not department_id or not access_token:

            st.error(
                "Your authenticated department or session information "
                "is missing. Please log in again."
            )

        else:

            # -------------------------------------------------
            # CREATE DEPARTMENT USER
            # -------------------------------------------------

            with st.container(border=True):

                st.subheader("➕ Create Department User")

                with st.form(
                    "department_admin_create_user_form",
                    clear_on_submit=True,
                ):

                    new_user_full_name = st.text_input(
                        "Full Name",
                        placeholder="Enter the user's full name",
                        max_chars=150,
                    )

                    new_user_email = st.text_input(
                        "Email Address",
                        placeholder="user@example.com",
                        max_chars=255,
                    )

                    new_user_password = st.text_input(
                        "Initial Password",
                        type="password",
                        help="The password must contain at least 8 characters.",
                    )

                    create_user_submitted = st.form_submit_button(
                        "Create Department User",
                        type="primary",
                        use_container_width=True,
                    )

                if create_user_submitted:

                    cleaned_full_name = new_user_full_name.strip()
                    cleaned_email = new_user_email.strip()
                    cleaned_password = new_user_password

                    if len(cleaned_full_name) < 2:
                        st.warning("Full Name must contain at least 2 characters.")

                    elif len(cleaned_email) < 5 or "@" not in cleaned_email:
                        st.warning("Enter a valid email address.")

                    elif len(cleaned_password) < 8:
                        st.warning("The initial password must contain at least 8 characters.")

                    else:

                        try:

                            with st.spinner("Creating Department User account..."):

                                created_user = api_client.create_user(
                                    token=access_token,
                                    full_name=cleaned_full_name,
                                    email=cleaned_email,
                                    password=cleaned_password,
                                    role_name="department_user",
                                    department_id=department_id,
                                )

                            st.session_state.user_feedback_message = (
                                f"User {created_user.get('code', '')} — "
                                f"{created_user.get('full_name', cleaned_full_name)} "
                                "was created successfully."
                            )
                            st.session_state.user_feedback_type = "success"
                            st.rerun()

                        except Exception as exc:

                            st.error(f"Unable to create user: {exc}")

            # -------------------------------------------------
            # EXISTING USERS: LIST AND EDIT
            # -------------------------------------------------

            st.divider()
            st.subheader("Existing Department Users")

            try:

                with st.spinner("Loading users in your department..."):

                    users_response = api_client.list_users(
                        token=access_token,
                        department_id=department_id,
                    )

                if not isinstance(users_response, list):
                    raise ValueError(
                        "The user-management endpoint returned an unexpected response format."
                    )

                managed_users = [
                    user for user in users_response
                    if isinstance(user, dict) and user.get("id")
                ]

                if managed_users:

                    active_users = sum(
                        1 for user in managed_users
                        if user.get("is_active", False)
                    )
                    inactive_users = len(managed_users) - active_users

                    metric_col1, metric_col2, metric_col3 = st.columns(3)

                    with metric_col1:
                        st.metric("Total Users", len(managed_users))

                    with metric_col2:
                        st.metric("Active Users", active_users)

                    with metric_col3:
                        st.metric("Inactive Users", inactive_users)

                    user_table = [
                        {
                            "User Code": user.get("code", "N/A"),
                            "Full Name": user.get("full_name", "N/A"),
                            "Email": user.get("email", "N/A"),
                            "Status": (
                                "Active"
                                if user.get("is_active", False)
                                else "Inactive"
                            ),
                        }
                        for user in managed_users
                    ]

                    st.dataframe(
                        user_table,
                        use_container_width=True,
                        hide_index=True,
                    )

                    user_lookup = {
                        user["id"]: user for user in managed_users
                    }
                    user_ids = list(user_lookup.keys())

                    st.markdown("### Edit User")

                    selected_user_id = st.selectbox(
                        "Select a Department User",
                        options=user_ids,
                        format_func=lambda value: (
                            f"{user_lookup[value].get('code', 'USR')} — "
                            f"{user_lookup[value].get('full_name', 'Unnamed User')}"
                        ),
                        key="department_admin_selected_user",
                    )

                    selected_user = user_lookup[selected_user_id]

                    with st.container(border=True):

                        st.caption(
                            f"User Code: {selected_user.get('code', 'N/A')}"
                        )

                        with st.form("department_admin_edit_user_form"):

                            edited_full_name = st.text_input(
                                "Full Name",
                                value=selected_user.get("full_name", ""),
                                max_chars=150,
                            )

                            edited_email = st.text_input(
                                "Email Address",
                                value=selected_user.get("email", ""),
                                max_chars=255,
                            )

                            edited_password = st.text_input(
                                "New Password (Optional)",
                                type="password",
                                help=(
                                    "Leave blank to keep the current password. "
                                    "If entered, use at least 8 characters."
                                ),
                            )

                            edited_is_active = st.selectbox(
                                "Account Status",
                                options=[True, False],
                                index=0 if selected_user.get("is_active", False) else 1,
                                format_func=lambda value: (
                                    "Active" if value else "Inactive"
                                ),
                            )

                            save_user_submitted = st.form_submit_button(
                                "Save Changes",
                                type="primary",
                                use_container_width=True,
                            )

                        if save_user_submitted:

                            cleaned_full_name = edited_full_name.strip()
                            cleaned_email = edited_email.strip()
                            password_value = edited_password

                            if len(cleaned_full_name) < 2:
                                st.warning("Full Name must contain at least 2 characters.")

                            elif (
                                len(cleaned_email) < 5
                                or "@" not in cleaned_email
                                or "." not in cleaned_email.rsplit("@", 1)[-1]
                            ):
                                st.warning("Enter a valid email address.")

                            elif password_value and len(password_value) < 8:
                                st.warning(
                                    "The new password must contain at least 8 characters."
                                )

                            else:

                                profile_changed = (
                                    cleaned_full_name != selected_user.get("full_name", "")
                                    or cleaned_email.lower() != selected_user.get("email", "").lower()
                                )
                                password_changed = bool(password_value)
                                status_changed = (
                                    edited_is_active
                                    != selected_user.get("is_active", False)
                                )

                                if not (
                                    profile_changed
                                    or password_changed
                                    or status_changed
                                ):

                                    st.info("No changes were made to this user.")

                                else:

                                    completed_updates = []
                                    update_errors = []

                                    with st.spinner("Saving user changes..."):

                                        if profile_changed:

                                            profile_payload = {}

                                            if cleaned_full_name != selected_user.get("full_name", ""):
                                                profile_payload["full_name"] = cleaned_full_name

                                            if cleaned_email.lower() != selected_user.get("email", "").lower():
                                                profile_payload["email"] = cleaned_email

                                            try:

                                                api_client.update_user(
                                                    token=access_token,
                                                    user_id=selected_user_id,
                                                    **profile_payload,
                                                )
                                                completed_updates.append("profile")

                                            except Exception as exc:
                                                update_errors.append(
                                                    f"Profile update: {exc}"
                                                )

                                        if password_changed:

                                            try:

                                                api_client.reset_user_password(
                                                    token=access_token,
                                                    user_id=selected_user_id,
                                                    new_password=password_value,
                                                )
                                                completed_updates.append("password")

                                            except Exception as exc:
                                                update_errors.append(
                                                    f"Password reset: {exc}"
                                                )

                                        if status_changed:

                                            try:

                                                api_client.update_user_status(
                                                    token=access_token,
                                                    user_id=selected_user_id,
                                                    is_active=edited_is_active,
                                                )
                                                completed_updates.append("status")

                                            except Exception as exc:
                                                update_errors.append(
                                                    f"Account status update: {exc}"
                                                )

                                    if update_errors:

                                        if completed_updates:
                                            st.warning(
                                                "Some changes were saved, but other updates failed. "
                                                "Review the messages below and reload the user record."
                                            )
                                        else:
                                            st.error(
                                                "No changes could be saved."
                                            )

                                        for error in update_errors:
                                            st.error(error)

                                    elif completed_updates:

                                        st.session_state.user_feedback_message = (
                                            f"Changes to {selected_user.get('code', 'the selected user')} "
                                            "were saved successfully."
                                        )
                                        st.session_state.user_feedback_type = "success"
                                        st.rerun()

                else:

                    st.info(
                        "No Department User accounts are currently available. "
                        "Use the form above to create the first account."
                    )

            except Exception as exc:

                st.error(f"Unable to load or manage users: {exc}")

            feedback_message = st.session_state.pop(
                "user_feedback_message",
                None,
            )
            feedback_type = st.session_state.pop(
                "user_feedback_type",
                "success",
            )

            if feedback_message:

                if feedback_type == "success":
                    st.success(feedback_message)
                else:
                    st.info(feedback_message)

    # -----------------------------------------------------
    # AI Troubleshooting Assistant
    # -----------------------------------------------------

    with chat_tab:

        render_html("""
            <div class="section-heading">
                Industrial Troubleshooting Assistant
            </div>
        """)

        render_html("""
            <div class="section-description">
                Ask questions about technical manuals available to your
                authorized department.
            </div>
        """)

        selected_chat_type_id = None

        with st.expander("Search settings"):

            if available_types:

                chat_type_options = [None] + type_ids

                selected_chat_type_id = st.selectbox(
                    "Restrict search to a document Type",
                    options=chat_type_options,
                    format_func=lambda value: (
                        "All available Types"
                        if value is None
                        else (
                            f"{type_lookup[value]['code']} — "
                            f"{type_lookup[value]['name']}"
                        )
                    ),
                    key="chat_type_filter",
                )

            limit = st.slider(
                "Maximum retrieved passages",
                min_value=1,
                max_value=20,
                value=5,
            )

        with st.form("chat_form"):

            question = st.text_area(
                "Your question",
                placeholder=(
                    "Example: What is the recommended furnace "
                    "operating temperature?"
                ),
                height=110,
            )

            ask_submitted = st.form_submit_button(
                "Ask AI Assistant",
                type="primary",
                use_container_width=True,
            )

        if ask_submitted:

            if len(question.strip()) < 3:

                st.warning(
                    "Please enter a question of at least 3 characters."
                )

            else:

                try:

                    with st.spinner(
                        "Searching technical knowledge and generating an answer..."
                    ):

                        result = api_client.ask_question(
                            token=st.session_state.access_token,
                            query=question.strip(),
                            department_id=st.session_state.department_id,
                            type_id=selected_chat_type_id or "",
                            limit=limit,
                        )

                    st.session_state.chat_history.append(
                        result
                    )

                except Exception as exc:

                    st.error(
                        f"Question failed: {exc}"
                    )

        # Display previous questions and answers.

        for item in reversed(
            st.session_state.chat_history
        ):

            st.divider()

            with st.container(border=True):

                st.markdown(
                    "**Your Question**"
                )

                st.write(
                    item.get("question", "")
                )

                st.markdown(
                    "**AI-Generated Answer**"
                )

                st.write(
                    item.get("answer", "")
                )

                st.caption(
                    f"Status: {item.get('status', 'unknown')} | "
                    f"Model: {item.get('model_name', 'N/A')}"
                )

                sources = item.get(
                    "sources",
                    [],
                )

                if sources:

                    with st.expander(
                        f"📚 Sources and References ({len(sources)})"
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

                            st.write(
                                "Retrieval score: "
                                f"{source.get('retrieval_score', 'N/A')}"
                            )

                            st.divider()


def _show_type_feedback(action: str):
    """
    Display and clear feedback only at the matching Type action location.

    The action/message are stored before st.rerun(), then consumed when
    Streamlit renders the same action's location on the next run.
    """

    if st.session_state.get("type_feedback_action") != action:
        return

    message = st.session_state.pop(
        "type_feedback_message",
        None,
    )
    st.session_state.pop("type_feedback_action", None)

    if message:
        st.success(message)


def render_html(markup: str):
    """Render HTML without Streamlit Markdown reformatting it."""

    import textwrap

    cleaned_markup = textwrap.dedent(markup).strip()
    st.html(cleaned_markup)
