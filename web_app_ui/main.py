
"""
Enterprise Agentic AI Platform - Streamlit Frontend

Purpose:
Provide authentication, session management, shared navigation,
and role-based access to the platform dashboards.

Architecture:
Streamlit Main Application -> Role Dashboard -> API Client -> FastAPI Backend
"""

import os
import html
import textwrap

import streamlit as st

from api_client import APIClient, APIError
from dept_admin import render_dashboard as render_department_admin_dashboard
from dept_user import render_dashboard as render_department_user_dashboard
from super_admin import render_dashboard as render_super_admin_dashboard


# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Enterprise AI Platform",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------
# Backend configuration
# ---------------------------------------------------------

API_BASE_URL = os.getenv(
    "ENTERPRISE_API_BASE_URL",
    "http://127.0.0.1:8000",
)

api_client = APIClient(base_url=API_BASE_URL)


# ---------------------------------------------------------
# Load external stylesheet
# ---------------------------------------------------------

def load_stylesheet():
    """
    Load CSS from styles.css located beside this Python file.

    The stylesheet contains presentation rules only.
    Application logic remains in Python.
    """

    stylesheet_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "styles.css",
    )

    try:
        with open(
            stylesheet_path,
            "r",
            encoding="utf-8",
        ) as stylesheet_file:
            css_content = stylesheet_file.read()

    except FileNotFoundError:
        st.error(
            f"External stylesheet not found: {stylesheet_path}"
        )
        st.stop()

    st.markdown(
        f"<style>\n{css_content}\n</style>",
        unsafe_allow_html=True,
    )


load_stylesheet()


# ---------------------------------------------------------
# HTML rendering helper
# ---------------------------------------------------------

def render_html(markup: str):
    """
    Render HTML using Streamlit's dedicated HTML component.

    st.html() prevents Streamlit Markdown from interpreting
    HTML markup as a code block when indentation is present.
    """

    cleaned_markup = textwrap.dedent(markup).strip()

    st.html(cleaned_markup)


# ---------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------

DEFAULT_SESSION_STATE = {
    "access_token": None,
    "user_code": None,
    "user_role": None,
    "current_user": None,
    "organization_id": None,
    "department_id": None,
    "chat_history": [],
}

for key, default_value in DEFAULT_SESSION_STATE.items():

    if key not in st.session_state:
        st.session_state[key] = default_value


# ---------------------------------------------------------
# User Code normalization
# ---------------------------------------------------------

def normalize_user_code():
    """Convert the entered User Code to uppercase."""

    entered_code = st.session_state.get(
        "login_user_code",
        "",
    )

    st.session_state.login_user_code = (
        entered_code.strip().upper()
    )


# ---------------------------------------------------------
# Retrieve authenticated user information
# ---------------------------------------------------------

if st.session_state.access_token and not st.session_state.user_role:

    try:

        current_user = api_client.get_current_user(
            token=st.session_state.access_token,
        )

        user_role = current_user.get("role")

        allowed_roles = (
            "super_admin",
            "department_admin",
            "department_user",
        )

        if user_role not in allowed_roles:
            raise APIError(
                "Your account has an unsupported role."
            )

        st.session_state.current_user = current_user
        st.session_state.user_role = user_role

    except APIError as exc:

        st.error(
            f"Unable to retrieve authenticated user details: {exc}"
        )

        st.info(
            "Please log out and sign in again after verifying "
            "the backend authentication endpoint."
        )

        st.stop()


# ---------------------------------------------------------
# Load authorized Types
# ---------------------------------------------------------

available_types = []
type_lookup = {}
type_ids = []

if st.session_state.access_token:

    try:

        available_types = api_client.list_types(
            token=st.session_state.access_token,
            department_id=st.session_state.department_id,
        )

        type_lookup = {
            item["id"]: item
            for item in available_types
        }

        type_ids = list(type_lookup.keys())

    except APIError as exc:

        st.error(f"Unable to load document Types: {exc}")

        st.info(
            "Your session may have expired. "
            "Please log out and sign in again."
        )

        st.stop()


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

with st.sidebar:

    render_html("""
        <div class="sidebar-brand">
            🏭 Enterprise AI
        </div>

        <div class="sidebar-subtitle">
            INDUSTRIAL KNOWLEDGE PLATFORM
        </div>
    """)

    st.divider()

    if st.session_state.access_token:

        render_html("""
            <div class="sidebar-card">
                <div class="sidebar-card-label">
                    ACCOUNT STATUS
                </div>

                <div class="sidebar-card-value">
                    ● Authenticated
                </div>
            </div>
        """)

        user_code_display = html.escape(
            str(st.session_state.user_code or "")
        )

        role_display = html.escape(
            str(st.session_state.user_role or "")
            .replace("_", " ")
            .title()
        )

        organization_display = html.escape(
            str(
                st.session_state.get(
                    "organization_label",
                    "",
                )
            )
        )

        department_display = html.escape(
            str(
                st.session_state.get(
                    "department_label",
                    "",
                )
            )
        )

        render_html(f"""
            <div class="sidebar-card">
                <div class="sidebar-card-label">
                    USER CODE
                </div>

                <div class="sidebar-card-value">
                    {user_code_display}
                </div>
            </div>

            <div class="sidebar-card">
                <div class="sidebar-card-label">
                    ACCOUNT ROLE
                </div>

                <div class="sidebar-card-value">
                    {role_display}
                </div>
            </div>

            <div class="sidebar-card">
                <div class="sidebar-card-label">
                    ORGANIZATION
                </div>

                <div class="sidebar-card-value">
                    {organization_display}
                </div>
            </div>

            <div class="sidebar-card">
                <div class="sidebar-card-label">
                    DEPARTMENT
                </div>

                <div class="sidebar-card-value">
                    {department_display}
                </div>
            </div>
        """)

        st.divider()

        st.markdown("**Available Types**")

        if type_lookup:

            for type_id in type_ids:

                item = type_lookup[type_id]

                type_code = html.escape(
                    str(item.get("code", ""))
                )

                type_name = html.escape(
                    str(item.get("name", ""))
                )

                render_html(f"""
                    <div class="sidebar-type-item">
                        <div class="sidebar-type-code">
                            {type_code}
                        </div>

                        <div class="sidebar-type-name">
                            {type_name}
                        </div>
                    </div>
                """)

        else:

            st.caption("No active Types available.")

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True,
        ):

            for key, default_value in DEFAULT_SESSION_STATE.items():
                st.session_state[key] = default_value

            for key in (
                "organization_label",
                "department_label",
                "login_user_code",
                "login_password",
                "department_user_chat_history",
                "super_admin_last_ai_result",
                "super_admin_last_ai_question",
            ):

                if key in st.session_state:
                    del st.session_state[key]

            st.rerun()

    else:

        st.caption("Secure organization access")

        st.info(
            "Sign in to access the platform."
        )


# ---------------------------------------------------------
# Application header
# ---------------------------------------------------------

render_html("""
    <div class="hero">
        <h1>Enterprise Agentic AI Platform</h1>

        <p>
            Intelligent document management and
            industrial troubleshooting assistant
        </p>
    </div>
""")


# ---------------------------------------------------------
# Login screen
# ---------------------------------------------------------

if not st.session_state.access_token:

    try:

        organizations = api_client.list_organizations()

    except APIError as exc:

        st.error(
            f"Unable to load organizations: {exc}"
        )

        st.stop()

    if not organizations:

        st.warning(
            "No active organizations are available."
        )

        st.stop()

    organization_lookup = {
        item["id"]: item
        for item in organizations
    }

    organization_ids = list(
        organization_lookup.keys()
    )

    login_column, visual_column = st.columns(
        [6, 4],
        gap="large",
        vertical_alignment="center",
    )

    # -----------------------------------------------------
    # Login form
    # -----------------------------------------------------

    with login_column:

        render_html("""
            <div class="login-heading">
                Welcome back
            </div>
        """)

        render_html("""
            <div class="login-description">
                Select your organization and department, then enter your
                system-generated User Code and password.
            </div>
        """)

        with st.container(border=True):

            render_html("""
                <div class="login-label">
                    SECURE ORGANIZATION ACCESS
                </div>
            """)

            selected_organization_id = st.selectbox(
                "Organization",
                options=organization_ids,
                format_func=lambda value: (
                    f"{organization_lookup[value]['code']} — "
                    f"{organization_lookup[value]['name']}"
                ),
                key="login_organization",
            )

            try:

                departments = api_client.list_departments(
                    organization_id=selected_organization_id
                )

            except APIError as exc:

                st.error(
                    f"Unable to load departments: {exc}"
                )

                st.stop()

            if not departments:

                st.warning(
                    "This organization has no active departments."
                )

                st.stop()

            department_lookup = {
                item["id"]: item
                for item in departments
            }

            department_ids = list(
                department_lookup.keys()
            )

            selected_department_id = st.selectbox(
                "Department",
                options=department_ids,
                format_func=lambda value: (
                    f"{department_lookup[value]['code']} — "
                    f"{department_lookup[value]['name']}"
                ),
                key=f"login_department_{selected_organization_id}",
            )

            st.divider()

            user_code = st.text_input(
                "User Code",
                placeholder="Example: USR-101",
                help="Enter your system-generated User Code.",
                key="login_user_code",
                on_change=normalize_user_code,
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login_password",
            )

            login_submitted = st.button(
                "Sign in securely",
                type="primary",
                use_container_width=True,
            )

            if login_submitted:

                normalized_code = user_code.strip().upper()

                if not normalized_code or not password:

                    st.warning(
                        "Please enter your User Code and password."
                    )

                else:

                    try:

                        with st.spinner("Authenticating..."):

                            result = api_client.login(
                                organization_id=selected_organization_id,
                                department_id=selected_department_id,
                                user_code=normalized_code,
                                password=password,
                            )

                            current_user = api_client.get_current_user(
                                token=result["access_token"],
                            )

                        user_role = current_user.get("role")

                        allowed_roles = (
                            "super_admin",
                            "department_admin",
                            "department_user",
                        )

                        if user_role not in allowed_roles:
                            raise APIError(
                                "Your account has an unsupported role."
                            )

                        selected_organization = (
                            organization_lookup[
                                selected_organization_id
                            ]
                        )

                        selected_department = (
                            department_lookup[
                                selected_department_id
                            ]
                        )

                        st.session_state.access_token = (
                            result["access_token"]
                        )

                        st.session_state.user_code = (
                            normalized_code
                        )

                        st.session_state.user_role = user_role
                        st.session_state.current_user = current_user

                        st.session_state.organization_id = (
                            selected_organization_id
                        )

                        st.session_state.department_id = (
                            selected_department_id
                        )

                        st.session_state.organization_label = (
                            f"{selected_organization['code']} — "
                            f"{selected_organization['name']}"
                        )

                        st.session_state.department_label = (
                            f"{selected_department['code']} — "
                            f"{selected_department['name']}"
                        )

                        st.session_state.chat_history = []
                        st.session_state.department_user_chat_history = []

                        st.rerun()

                    except (APIError, KeyError) as exc:

                        st.error(
                            f"Login failed: {exc}"
                        )

        render_html("""
            <div class="login-footer">
                Protected enterprise access · Authorized users only
            </div>
        """)

    # -----------------------------------------------------
    # Industrial visual panel
    # -----------------------------------------------------

    with visual_column:

        render_html("""
            <div class="industrial-panel">

                <div class="industrial-eyebrow">
                    INTELLIGENCE FOR INDUSTRY
                </div>

                <div class="industrial-title">
                    Knowledge that keeps industry moving.
                </div>

                <div class="industrial-description">
                    Transform technical manuals into actionable intelligence.
                    Find answers, understand equipment, and make informed
                    troubleshooting decisions.
                </div>

                <div class="document-visual">

                    <div class="document-top">
                        <span>TECHNICAL KNOWLEDGE LIBRARY</span>
                        <span>● LIVE</span>
                    </div>

                    <div class="document-card">
                        <div class="document-icon">📘</div>

                        <div>
                            <div class="document-name">
                                Furnace Technical Manual
                            </div>

                            <div class="document-detail">
                                Equipment documentation · PDF
                            </div>
                        </div>
                    </div>

                    <div class="document-card">
                        <div class="document-icon">⚙️</div>

                        <div>
                            <div class="document-name">
                                Industrial Equipment Data
                            </div>

                            <div class="document-detail">
                                Technical specifications
                            </div>
                        </div>
                    </div>

                    <div class="document-card">
                        <div class="document-icon">🔍</div>

                        <div>
                            <div class="document-name">
                                AI Knowledge Retrieval
                            </div>

                            <div class="document-detail">
                                Context-based answers and references
                            </div>
                        </div>
                    </div>

                </div>

                <div class="industrial-bottom">
                    ENGINEERING · KNOWLEDGE · INTELLIGENCE
                </div>

            </div>
        """)

    st.stop()


# ---------------------------------------------------------
# Role-based dashboard routing
# ---------------------------------------------------------

user_role = st.session_state.user_role

if user_role == "department_admin":

    render_department_admin_dashboard(
        api_client=api_client,
        available_types=available_types,
        type_lookup=type_lookup,
        type_ids=type_ids,
    )

elif user_role == "department_user":

    render_department_user_dashboard(
        api_client=api_client,
        available_types=available_types,
        type_lookup=type_lookup,
        type_ids=type_ids,
    )

elif user_role == "super_admin":

    render_super_admin_dashboard(
        api_client=api_client,
        available_types=available_types,
        type_lookup=type_lookup,
        type_ids=type_ids,
    )

else:

    st.error(
        "Your account role is not recognized. Please contact the system administrator."
    )
