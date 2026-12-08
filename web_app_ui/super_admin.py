
"""
Purpose:
Provides the organization-wide Super Admin dashboard.

Responsibilities:
- Display organization-wide operational statistics.
- Manage departments.
- Manage Types across departments.
- Manage Department Admin and Department User accounts.
- Upload and monitor documents across departments.
- Display document libraries in a compact two-line layout.
- Provide AI troubleshooting across departments and Types.

Document revision history and revision uploads are prepared as optional
integrations. They become fully operational after the corresponding
backend endpoint and API client methods are added.
"""

import streamlit as st


# =============================================================
# HELPER FUNCTIONS
# =============================================================

def _get_token():
    return st.session_state.get("access_token")


def _get_organization_id():
    return st.session_state.get("organization_id")



def _set_feedback(message, status="success", section="overview"):
    """
    Store transaction feedback for the relevant dashboard section.

    Supported statuses:
    - success
    - error
    - warning
    """

    st.session_state["super_admin_feedback"] = {
        "message": str(message),
        "status": status,
        "section": section,
    }


def _render_feedback(section):
    """Display saved transaction feedback inside its relevant section."""

    feedback = st.session_state.get("super_admin_feedback")

    if not feedback or feedback.get("section") != section:
        return

    message = feedback.get("message", "")
    status = feedback.get("status", "success")

    if status == "success":
        st.success(message)

    elif status == "error":
        st.error(message)

    elif status == "warning":
        st.warning(message)

    if st.button(
        "Dismiss message",
        key=f"super_admin_dismiss_{section}",
    ):
        st.session_state.pop("super_admin_feedback", None)
        st.rerun()


def _show_error(error, section="overview"):
    """
    Save an error and display it immediately in the relevant section.
    """

    _set_feedback(error, "error", section)
    st.error(str(error))


def _get_departments(api_client, token):
    """Retrieve all departments managed by the Super Admin."""

    result = api_client.list_managed_departments(token)

    if isinstance(result, dict):
        return result.get("departments", result.get("items", []))

    return result or []


def _get_types(api_client, token, department_id):
    """Retrieve Types for a selected department, including inactive ones."""

    result = api_client.list_types(
        token,
        department_id=department_id,
        include_inactive=True,
    )

    if isinstance(result, dict):
        return result.get("types", result.get("items", []))

    return result or []


def _get_users(api_client, token):
    """Retrieve organization-wide users."""

    result = api_client.list_users(token)

    if isinstance(result, dict):
        return result.get("users", result.get("items", []))

    return result or []


def _get_documents(api_client, token, type_id):
    """Retrieve the latest revision of each document under a Type."""

    result = api_client.list_documents(token, type_id)

    if isinstance(result, dict):
        return result.get("documents", [])

    return result or []


def _format_file_size(size_bytes):
    """Convert file size into a readable format."""

    size_bytes = size_bytes or 0

    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"

    return f"{size_bytes / 1024:.1f} KB"


def _department_label(department):
    code = department.get("code", "")
    name = department.get("name", "Unnamed Department")
    return f"{code} | {name}" if code else name


def _type_label(type_record):
    code = type_record.get("code", "")
    name = type_record.get("name", "Unnamed Type")
    return f"{code} | {name}" if code else name


def _user_label(user):
    code = user.get("code", "")
    name = user.get("full_name", "Unnamed User")
    email = user.get("email", "")

    if code:
        return f"{code} | {name} ({email})"

    return f"{name} ({email})"


def _department_lookup(departments):
    return {
        str(department["id"]): _department_label(department)
        for department in departments
    }


def _type_lookup(types):
    return {
        str(type_record["id"]): _type_label(type_record)
        for type_record in types
    }


# =============================================================
# DASHBOARD ENTRY POINT
# =============================================================


def render_dashboard(
    api_client,
    available_types=None,
    type_lookup=None,
    type_ids=None,
):
    """
    Render the organization-wide Super Admin dashboard.

    The shared arguments are retained for compatibility with main.py.
    The Super Admin dashboard retrieves its own department-specific
    Types because the shared login data contains only one department.
    """

    token = _get_token()

    if not token:
        st.error("Your session has expired. Please log in again.")
        return

    st.title("Super Admin Dashboard")
    st.caption("Organization-wide administration and monitoring")

    # Retrieve organization-wide departments.
    try:
        departments = _get_departments(api_client, token)
    except Exception as error:
        st.error(f"Unable to load departments: {error}")
        return

    # Retrieve organization-wide users.
    try:
        users = _get_users(api_client, token)
    except Exception:
        users = []

    # Retrieve Types across all departments.
    all_types = []
    types_by_department = {}

    for department in departments:
        department_id = str(department["id"])

        try:
            department_types = _get_types(
                api_client,
                token,
                department_id,
            )
        except Exception:
            department_types = []

        types_by_department[department_id] = department_types
        all_types.extend(department_types)

    # Retrieve document counts across all Types.
    all_documents = []

    for type_record in all_types:
        try:
            documents = _get_documents(
                api_client,
                token,
                str(type_record["id"]),
            )

            for document in documents:
                document["_type_name"] = type_record.get("name", "")
                document["_type_id"] = str(type_record["id"])
                all_documents.append(document)

        except Exception:
            continue

    # ---------------------------------------------------------
    # DASHBOARD NAVIGATION
    # ---------------------------------------------------------

    overview_tab, departments_tab, types_tab, users_tab, documents_tab, ai_tab = (
        st.tabs(
            [
                "📊 Overview",
                "🏢 Departments",
                "⚙️ Types",
                "👥 Users",
                "📁 Documents",
                "💬 AI Troubleshooting",
            ],
            key="super_admin_dashboard_tabs",
            on_change="rerun",
        )
    )

    # ---------------------------------------------------------
    # OVERVIEW
    # ---------------------------------------------------------

    with overview_tab:
        _render_overview(
            departments,
            all_types,
            users,
            all_documents,
        )

    # ---------------------------------------------------------
    # DEPARTMENTS
    # ---------------------------------------------------------

    with departments_tab:
        _render_departments(
            api_client,
            token,
            departments,
        )

    # ---------------------------------------------------------
    # TYPES
    # ---------------------------------------------------------

    with types_tab:
        _render_types(
            api_client,
            token,
            departments,
            types_by_department,
        )

    # ---------------------------------------------------------
    # USERS
    # ---------------------------------------------------------

    with users_tab:
        _render_users(
            api_client,
            token,
            departments,
            users,
        )

    # ---------------------------------------------------------
    # DOCUMENTS
    # ---------------------------------------------------------

    with documents_tab:
        _render_documents(
            api_client,
            token,
            departments,
            types_by_department,
        )

    # ---------------------------------------------------------
    # AI TROUBLESHOOTING
    # ---------------------------------------------------------

    with ai_tab:
        _render_ai_troubleshooting(
            api_client,
            token,
            departments,
            types_by_department,
        )



# =============================================================
# 1. OVERVIEW
# =============================================================

def _render_overview(
    departments,
    types,
    users,
    documents,
):
    st.subheader("Organization Overview")

    active_departments = sum(
        1 for item in departments if item.get("is_active", True)
    )

    active_types = sum(
        1 for item in types if item.get("is_active", True)
    )

    active_users = sum(
        1 for item in users if item.get("is_active", True)
    )

    completed_documents = sum(
        1
        for item in documents
        if item.get("processing_status") == "completed"
    )

    failed_documents = sum(
        1
        for item in documents
        if item.get("processing_status") == "failed"
    )

    processing_documents = sum(
        1
        for item in documents
        if item.get("processing_status") in ("pending", "processing")
    )

    columns = st.columns(4)

    columns[0].metric(
        "Departments",
        len(departments),
        help=f"{active_departments} active",
    )

    columns[1].metric(
        "Types",
        len(types),
        help=f"{active_types} active",
    )

    columns[2].metric(
        "Users",
        len(users),
        help=f"{active_users} active",
    )

    columns[3].metric(
        "Documents",
        len(documents),
    )

    st.divider()

    st.markdown("#### Document Processing")

    columns = st.columns(3)

    columns[0].metric("Completed", completed_documents)
    columns[1].metric("Processing / Pending", processing_documents)
    columns[2].metric("Failed", failed_documents)

    st.divider()

    st.markdown("#### Department Summary")

    if not departments:
        st.info("No departments have been created.")
        return

    for department in departments:
        department_id = str(department["id"])

        department_types = [
            item for item in types
            if str(item.get("department_id")) == department_id
        ]

        department_users = [
            item for item in users
            if str(item.get("department_id")) == department_id
        ]

        with st.container(border=True):
            columns = st.columns([3, 1, 1, 1])

            columns[0].markdown(
                f"**{_department_label(department)}**"
            )

            columns[1].caption(
                f"Types: {len(department_types)}"
            )

            columns[2].caption(
                f"Users: {len(department_users)}"
            )

            columns[3].caption(
                "Active" if department.get("is_active", True)
                else "Inactive"
            )


# =============================================================
# 2. DEPARTMENT MANAGEMENT
# =============================================================


def _render_departments(api_client, token, departments):
    st.subheader("Departments Management")

    # Display feedback inside the Departments section.
    _render_feedback("departments")

    create_tab, manage_tab = st.tabs(
        ["Create Department", "Manage Departments"]
    )

    # ---------------------------------------------------------
    # CREATE DEPARTMENT
    # ---------------------------------------------------------

    with create_tab:
        with st.form("create_department_form"):
            department_name = st.text_input(
                "Department Name",
                placeholder="e.g. Production",
            )

            description = st.text_area(
                "Description",
                placeholder="Optional department description",
            )

            submitted = st.form_submit_button(
                "Create Department",
                type="primary",
            )

        if submitted:
            if not department_name.strip():
                _set_feedback(
                    "Department name is required.",
                    status="error",
                    section="departments",
                )
                st.rerun()

            else:
                try:
                    api_client.create_department(
                        token,
                        organization_id=_get_organization_id(),
                        name=department_name.strip(),
                        description=description.strip(),
                    )

                    _set_feedback(
                        "Department created successfully.",
                        section="departments",
                    )
                    st.rerun()

                except Exception as error:
                    _show_error(error, section="departments")

    # ---------------------------------------------------------
    # MANAGE DEPARTMENTS
    # ---------------------------------------------------------

    with manage_tab:
        if not departments:
            st.info("No departments are available.")
            return

        department_options = {
            str(item["id"]): _department_label(item)
            for item in departments
        }

        selected_id = st.selectbox(
            "Select Department",
            options=list(department_options.keys()),
            format_func=lambda value: department_options[value],
            key="super_admin_department_manage",
        )

        selected = next(
            item for item in departments
            if str(item["id"]) == selected_id
        )

        with st.form("edit_department_form"):
            name = st.text_input(
                "Department Name",
                value=selected.get("name", ""),
            )

            description = st.text_area(
                "Description",
                value=selected.get("description") or "",
            )

            active = st.checkbox(
                "Department Active",
                value=selected.get("is_active", True),
            )

            submitted = st.form_submit_button(
                "Save Changes",
                type="primary",
            )

        if submitted:
            if not name.strip():
                _set_feedback(
                    "Department name is required.",
                    status="error",
                    section="departments",
                )
                st.rerun()

            else:
                try:
                    api_client.update_department(
                        token,
                        department_id=selected_id,
                        name=name.strip(),
                        description=description.strip(),
                        is_active=active,
                    )

                    _set_feedback(
                        "Department updated successfully.",
                        section="departments",
                    )
                    st.rerun()

                except Exception as error:
                    _show_error(error, section="departments")

# =============================================================
# 3. TYPE MANAGEMENT
# =============================================================


def _render_types(
    api_client,
    token,
    departments,
    types_by_department,
):
    st.subheader("Types Management")

    # Display feedback inside the Types section.
    _render_feedback("types")

    if not departments:
        st.info("Create a department before managing Types.")
        return

    department_options = {
        str(item["id"]): _department_label(item)
        for item in departments
    }

    selected_department_id = st.selectbox(
        "Select Department",
        options=list(department_options.keys()),
        format_func=lambda value: department_options[value],
        key="super_admin_type_department",
    )

    selected_department_types = types_by_department.get(
        selected_department_id,
        [],
    )

    create_tab, manage_tab = st.tabs(
        ["Create Type", "Manage Types"]
    )

    # ---------------------------------------------------------
    # CREATE TYPE
    # ---------------------------------------------------------

    with create_tab:
        form_version = st.session_state.get(
            "super_admin_type_form_version",
            0,
        )

        with st.form(
            f"super_admin_create_type_form_{form_version}"
        ):
            name = st.text_input(
                "Type Name",
                placeholder="e.g. Furnace Manuals",
                key=f"super_admin_new_type_name_{form_version}",
            )

            description = st.text_area(
                "Description",
                placeholder="Optional Type description",
                key=f"super_admin_new_type_description_{form_version}",
            )

            submitted = st.form_submit_button(
                "Create Type",
                type="primary",
            )

        if submitted:
            if not name.strip():
                _set_feedback(
                    "Type name is required.",
                    status="error",
                    section="types",
                )
                st.rerun()

            else:
                try:
                    api_client.create_type(
                        token,
                        department_id=selected_department_id,
                        name=name.strip(),
                        description=description.strip(),
                    )

                    # Incrementing the form version creates new,
                    # empty widgets on the next Streamlit rerun.
                    st.session_state[
                        "super_admin_type_form_version"
                    ] = form_version + 1

                    _set_feedback(
                        "Type created successfully.",
                        section="types",
                    )

                    st.rerun()

                except Exception as error:
                    _show_error(error, section="types")

    # ---------------------------------------------------------
    # MANAGE TYPES
    # ---------------------------------------------------------

    with manage_tab:
        if not selected_department_types:
            st.info("No Types are available in this department.")
            return

        type_options = {
            str(item["id"]): _type_label(item)
            for item in selected_department_types
        }

        selected_type_id = st.selectbox(
            "Select Type",
            options=list(type_options.keys()),
            format_func=lambda value: type_options[value],
            key="super_admin_manage_type",
        )

        selected_type = next(
            item for item in selected_department_types
            if str(item["id"]) == selected_type_id
        )

        with st.form("super_admin_edit_type_form"):
            name = st.text_input(
                "Type Name",
                value=selected_type.get("name", ""),
            )

            description = st.text_area(
                "Description",
                value=selected_type.get("description") or "",
            )

            active = st.checkbox(
                "Type Active",
                value=selected_type.get("is_active", True),
            )

            submitted = st.form_submit_button(
                "Save Changes",
                type="primary",
            )

        if submitted:
            if not name.strip():
                _set_feedback(
                    "Type name is required.",
                    status="error",
                    section="types",
                )
                st.rerun()

            else:
                try:
                    api_client.update_type(
                        token,
                        type_id=selected_type_id,
                        name=name.strip(),
                        description=description.strip(),
                        is_active=active,
                    )

                    _set_feedback(
                        "Type updated successfully.",
                        section="types",
                    )

                    st.rerun()

                except Exception as error:
                    _show_error(error, section="types")



# =============================================================
# 4. USER MANAGEMENT
# =============================================================


def _render_users(
    api_client,
    token,
    departments,
    users,
):
    st.subheader("Users Management")

    # Display feedback inside the Users section.
    _render_feedback("users")

    if not departments:
        st.info("Create a department before creating department users.")
        return

    department_options = {
        str(item["id"]): _department_label(item)
        for item in departments
    }

    create_tab, manage_tab = st.tabs(
        ["Create User", "Manage Users"]
    )

    # ---------------------------------------------------------
    # CREATE USER
    # ---------------------------------------------------------

    with create_tab:
        with st.form("super_admin_create_user_form"):
            full_name = st.text_input("Full Name")
            email = st.text_input("Email Address")

            role = st.selectbox(
                "Role",
                options=[
                    "department_admin",
                    "department_user",
                ],
                format_func=lambda value: (
                    "Department Admin"
                    if value == "department_admin"
                    else "Department User"
                ),
            )

            department_id = st.selectbox(
                "Assign Department",
                options=list(department_options.keys()),
                format_func=lambda value: department_options[value],
            )

            password = st.text_input(
                "Initial Password",
                type="password",
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
            )

            submitted = st.form_submit_button(
                "Create User",
                type="primary",
            )

        if submitted:
            if not full_name.strip() or not email.strip():
                _set_feedback(
                    "Full name and email are required.",
                    status="error",
                    section="users",
                )
                st.rerun()

            elif not password:
                _set_feedback(
                    "Initial password is required.",
                    status="error",
                    section="users",
                )
                st.rerun()

            elif password != confirm_password:
                _set_feedback(
                    "Passwords do not match.",
                    status="error",
                    section="users",
                )
                st.rerun()

            else:
                try:
                    api_client.create_user(
                        token,
                        full_name=full_name.strip(),
                        email=email.strip(),
                        password=password,
                        role_name=role,
                        department_id=department_id,
                    )

                    _set_feedback(
                        "User created successfully.",
                        section="users",
                    )
                    st.rerun()

                except Exception as error:
                    _show_error(error, section="users")

    # ---------------------------------------------------------
    # MANAGE USERS
    # ---------------------------------------------------------

    with manage_tab:
        if not users:
            st.info("No users are available.")
            return

        manageable_users = [
            user for user in users
            if user.get("role") not in ("super_admin",)
            and user.get("role_name") != "super_admin"
        ]

        if not manageable_users:
            st.info("No department users or admins are available.")
            return

        user_options = {
            str(item["id"]): _user_label(item)
            for item in manageable_users
        }

        selected_user_id = st.selectbox(
            "Select User",
            options=list(user_options.keys()),
            format_func=lambda value: user_options[value],
            key="super_admin_manage_user",
        )

        selected_user = next(
            item for item in manageable_users
            if str(item["id"]) == selected_user_id
        )

        current_department_id = str(
            selected_user.get("department_id") or ""
        )

        if current_department_id not in department_options:
            current_department_id = list(department_options.keys())[0]

        current_role = selected_user.get(
            "role_name",
            selected_user.get("role", "department_user"),
        )

        if isinstance(current_role, dict):
            current_role = current_role.get("name", "department_user")

        role_options = [
            "department_admin",
            "department_user",
        ]

        if current_role not in role_options:
            current_role = "department_user"

        st.caption(
            "Update the user's profile, department assignment, "
            "account status, or password."
        )

        with st.form("super_admin_edit_user_form"):
            full_name = st.text_input(
                "Full Name",
                value=selected_user.get("full_name", ""),
            )

            email = st.text_input(
                "Email Address",
                value=selected_user.get("email", ""),
            )

            department_id = st.selectbox(
                "Assigned Department",
                options=list(department_options.keys()),
                index=list(department_options.keys()).index(
                    current_department_id
                ),
                format_func=lambda value: department_options[value],
            )

            role = st.selectbox(
                "Role",
                options=role_options,
                index=role_options.index(current_role),
                format_func=lambda value: (
                    "Department Admin"
                    if value == "department_admin"
                    else "Department User"
                ),
            )

            active = st.checkbox(
                "Account Active",
                value=selected_user.get("is_active", True),
            )

            st.markdown("**Optional Password Reset**")

            new_password = st.text_input(
                "New Password",
                type="password",
            )

            confirm_password = st.text_input(
                "Confirm New Password",
                type="password",
            )

            submitted = st.form_submit_button(
                "Save Changes",
                type="primary",
            )

        if submitted:
            if not full_name.strip() or not email.strip():
                _set_feedback(
                    "Full name and email are required.",
                    status="error",
                    section="users",
                )
                st.rerun()

            elif new_password and new_password != confirm_password:
                _set_feedback(
                    "The new passwords do not match.",
                    status="error",
                    section="users",
                )
                st.rerun()

            else:
                try:
                    # Update the user's name and email.
                    api_client.update_user(
                        token,
                        user_id=selected_user_id,
                        full_name=full_name.strip(),
                        email=email.strip(),
                    )

                    # Update account status when it has changed.
                    if active != selected_user.get("is_active", True):
                        api_client.update_user_status(
                            token,
                            user_id=selected_user_id,
                            is_active=active,
                        )

                    # Reset password only when a new one is supplied.
                    if new_password:
                        api_client.reset_user_password(
                            token,
                            user_id=selected_user_id,
                            new_password=new_password,
                        )

                    # Department and role changes are not yet supported
                    # by the current API client.
                    unsupported_changes = []

                    if department_id != current_department_id:
                        unsupported_changes.append(
                            "department reassignment"
                        )

                    if role != current_role:
                        unsupported_changes.append(
                            "role reassignment"
                        )

                    if unsupported_changes:
                        message = (
                            "Supported user changes were saved. "
                            "The following requested changes were not applied "
                            "because their API operations are not implemented: "
                            + ", ".join(unsupported_changes)
                            + "."
                        )

                        _set_feedback(
                            message,
                            status="warning",
                            section="users",
                        )
                    else:
                        _set_feedback(
                            "User changes saved successfully.",
                            section="users",
                        )

                    st.rerun()

                except Exception as error:
                    _show_error(error, section="users")

# =============================================================
# 5. DOCUMENT MANAGEMENT
# =============================================================


def _render_documents(
    api_client,
    token,
    departments,
    types_by_department,
):
    st.subheader("Document Management")

    # Display feedback inside the Documents section.
    _render_feedback("documents")

    if not departments:
        st.info("No departments are available.")
        return

    department_options = {
        str(item["id"]): _department_label(item)
        for item in departments
    }

    department_id = st.selectbox(
        "Select Department",
        options=list(department_options.keys()),
        format_func=lambda value: department_options[value],
        key="super_admin_document_department",
    )

    department_types = types_by_department.get(department_id, [])

    active_types = [
        item for item in department_types
        if item.get("is_active", True)
    ]

    if not active_types:
        st.info("No active Types are available in this department.")
        return

    type_options = {
        str(item["id"]): _type_label(item)
        for item in active_types
    }

    type_id = st.selectbox(
        "Select Type",
        options=list(type_options.keys()),
        format_func=lambda value: type_options[value],
        key="super_admin_document_type",
    )

    upload_tab, library_tab = st.tabs(
        ["Upload Documents", "Document Library"]
    )

    # ---------------------------------------------------------
    # UPLOAD DOCUMENTS
    # ---------------------------------------------------------

    with upload_tab:
        st.markdown("#### Upload New Documents")

        uploaded_files = st.file_uploader(
            "Select PDF files",
            type=["pdf"],
            accept_multiple_files=True,
            key="super_admin_document_upload",
        )

        if st.button(
            "Upload Selected Documents",
            type="primary",
            disabled=not uploaded_files,
            key="super_admin_upload_button",
        ):
            successful_uploads = 0
            failed_uploads = 0

            for uploaded_file in uploaded_files:
                try:
                    result = api_client.upload_document(
                        token,
                        file_name=uploaded_file.name,
                        file_bytes=uploaded_file.getvalue(),
                        type_id=type_id,
                        title=uploaded_file.name,
                    )

                    successful_uploads += 1

                    st.success(
                        f"{uploaded_file.name}: "
                        f"{result.get('message', 'Upload registered.')}"
                    )

                    st.caption(
                        f"Document: {result.get('document_code', 'N/A')} | "
                        f"Status: {result.get('processing_status', 'N/A')}"
                    )

                except Exception as error:
                    failed_uploads += 1

                    st.error(
                        f"Upload failed for {uploaded_file.name}: {error}"
                    )

            if successful_uploads and not failed_uploads:
                _set_feedback(
                    f"All {successful_uploads} document(s) "
                    "were uploaded successfully.",
                    section="documents",
                )

            elif successful_uploads and failed_uploads:
                _set_feedback(
                    f"{successful_uploads} document(s) uploaded successfully; "
                    f"{failed_uploads} upload(s) failed.",
                    status="warning",
                    section="documents",
                )

            elif failed_uploads:
                _set_feedback(
                    f"All {failed_uploads} document upload(s) failed. "
                    "See the individual error messages above.",
                    status="error",
                    section="documents",
                )

        st.divider()

        st.markdown("#### Upload a New Revision")

        st.info(
            "Revision upload requires the API client to support "
            "`existing_document_id`. This will be enabled after "
            "the API client enhancement."
        )

        try:
            documents = _get_documents(api_client, token, type_id)
        except Exception as error:
            _show_error(error, section="documents")
            documents = []

        if documents:
            document_options = {
                str(item["document_id"]): (
                    f"{item.get('document_code', '')} | "
                    f"{item.get('title') or item.get('original_filename', '')}"
                )
                for item in documents
            }

            st.selectbox(
                "Select Existing Document",
                options=list(document_options.keys()),
                format_func=lambda value: document_options[value],
                key="super_admin_revision_document",
            )

    # ---------------------------------------------------------
    # DOCUMENT LIBRARY
    # ---------------------------------------------------------

    with library_tab:
        st.markdown("#### Document Library")

        try:
            documents = _get_documents(api_client, token, type_id)
        except Exception as error:
            _show_error(error, section="documents")
            return

        if not documents:
            st.info("No documents are available under this Type.")
            return

        st.caption(
            f"{len(documents)} document(s) in this Type. "
            "Select a document to inspect its revision history."
        )

        for index, document in enumerate(documents):
            title = (
                document.get("title")
                or document.get("original_filename")
                or "Untitled Document"
            )

            document_code = document.get("document_code", "N/A")
            status = document.get("processing_status", "Unknown")
            revision_number = document.get("revision_number", "N/A")
            file_size = _format_file_size(
                document.get("file_size_bytes", 0)
            )
            filename = document.get("original_filename", "N/A")

            with st.container(border=True):
                st.markdown(f"**{title}**")

                st.caption(
                    f"{document_code} | {status.title()} | "
                    f"Revision: {revision_number} | "
                    f"File size: {file_size} | File: {filename}"
                )

                with st.expander("Document details and revision history"):
                    st.write(
                        f"**Document code:** {document_code}"
                    )

                    st.write(
                        f"**Latest revision:** {revision_number}"
                    )

                    st.write(
                        f"**Processing status:** {status}"
                    )

                    st.write(
                        f"**Uploaded:** {document.get('created_at', 'N/A')}"
                    )

                    if document.get("error_message"):
                        st.error(document["error_message"])

                    revision_method = getattr(
                        api_client,
                        "list_document_revisions",
                        None,
                    )

                    if callable(revision_method):
                        try:
                            revisions = revision_method(
                                token,
                                document["document_id"],
                            )

                            if isinstance(revisions, dict):
                                revisions = revisions.get(
                                    "revisions",
                                    revisions.get("items", []),
                                )

                            if not revisions:
                                st.info("No revision history was returned.")
                            else:
                                st.markdown("**Complete Revision History**")

                                for revision in revisions:
                                    st.markdown(
                                        f"- **Revision "
                                        f"{revision.get('revision_number', 'N/A')}** "
                                        f"| {revision.get('processing_status', 'Unknown')} "
                                        f"| {_format_file_size(revision.get('file_size_bytes', 0))} "
                                        f"| {revision.get('created_at', 'N/A')}"
                                    )

                        except Exception as error:
                            st.warning(
                                f"Could not load revision history: {error}"
                            )
                    else:
                        st.warning(
                            "Complete revision history will appear here "
                            "after the document revision-history API "
                            "and API client method are implemented."
                        )

                    st.markdown("**Latest Revision Processing Status**")

                    revision_id = document.get("revision_id")

                    if revision_id and st.button(
                        "Refresh Processing Status",
                        key=f"refresh_document_{index}",
                    ):
                        try:
                            result = api_client.get_document_status(
                                token,
                                revision_id,
                            )

                            status = result.get(
                                "processing_status",
                                "Unknown",
                            )

                            st.write(f"Status: {status}")

                            if result.get("error_message"):
                                st.error(result["error_message"])
                            else:
                                st.success(
                                    "Processing status retrieved successfully."
                                )

                        except Exception as error:
                            _show_error(error, section="documents")

# =============================================================
# 6. AI TROUBLESHOOTING
# =============================================================

def _render_ai_troubleshooting(
    api_client,
    token,
    departments,
    types_by_department,
):
    st.subheader("AI Troubleshooting")

    st.caption(
        "Ask questions using technical documents available "
        "across the organization."
    )

    if not departments:
        st.info("No departments are available.")
        return

    department_options = {
        str(item["id"]): _department_label(item)
        for item in departments
    }

    department_id = st.selectbox(
        "Select Department",
        options=list(department_options.keys()),
        format_func=lambda value: department_options[value],
        key="super_admin_ai_department",
    )

    department_types = [
        item for item in types_by_department.get(department_id, [])
        if item.get("is_active", True)
    ]

    type_options = {"": "All Types"}

    type_options.update(
        {
            str(item["id"]): _type_label(item)
            for item in department_types
        }
    )

    type_id = st.selectbox(
        "Search Scope",
        options=list(type_options.keys()),
        format_func=lambda value: type_options[value],
        key="super_admin_ai_type",
    )

    limit = st.slider(
        "Number of source passages",
        min_value=1,
        max_value=20,
        value=5,
        key="super_admin_ai_limit",
    )

    question = st.text_area(
        "Enter your question",
        placeholder="Describe the machine problem or technical question...",
        height=120,
        key="super_admin_ai_question",
    )

    if st.button(
        "Ask AI",
        type="primary",
        key="super_admin_ask_ai",
    ):
        if not question.strip():
            st.warning("Please enter a question.")
            return

        with st.spinner(
            "Searching technical documents and generating an answer..."
        ):
            try:
                result = api_client.ask_question(
                    token,
                    query=question.strip(),
                    department_id=department_id,
                    type_id=type_id,
                    limit=limit,
                )

                st.session_state["super_admin_last_ai_result"] = result
                st.session_state["super_admin_last_ai_question"] = (
                    question.strip()
                )

                _set_feedback("AI response generated successfully.")
                st.rerun()

            except Exception as error:
                _show_error(error)

    result = st.session_state.get("super_admin_last_ai_result")

    if not result:
        return

    st.divider()

    st.markdown("#### Question")
    st.write(
        st.session_state.get("super_admin_last_ai_question", "")
    )

    st.markdown("#### AI Answer")
    st.markdown(
        result.get("answer", "No answer was returned.")
    )

    columns = st.columns(2)

    columns[0].caption(
        f"Status: {result.get('status', 'N/A')}"
    )

    columns[1].caption(
        f"Model: {result.get('model_name', 'N/A')}"
    )

    sources = result.get("sources", [])

    st.markdown("#### Sources and References")

    if not sources:
        st.info("No source passages were returned.")
    else:
        for index, source in enumerate(sources, start=1):
            reference = source.get(
                "reference_id",
                f"S{index}",
            )

            display_name = source.get(
                "display_name",
                source.get("source_filename", "Document"),
            )

            filename = source.get("source_filename", "N/A")
            page = source.get("page_number", "N/A")
            score = source.get("retrieval_score", "N/A")

            with st.container(border=True):
                st.markdown(
                    f"**{reference} | {display_name}**"
                )

                st.caption(
                    f"File: {filename} | Page: {page} | "
                    f"Retrieval score: {score}"
                )
