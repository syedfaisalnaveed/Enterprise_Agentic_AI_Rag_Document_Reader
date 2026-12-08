"""
Enterprise Agentic AI Platform - API Client

Purpose:
Centralize HTTP communication between the Streamlit interface
and the existing FastAPI backend.

Responsibilities:
- Retrieve organization, department, Type and document data.
- Authenticate users using their system-generated User Code.
- Retrieve authenticated user information and role.
- Create, update, activate and deactivate Types.
- Create, retrieve and manage authorized user accounts.
- Upload individual PDF documents.
- Retrieve document processing status.
- Submit troubleshooting questions.
- Handle API errors consistently.

The API remains responsible for authentication, authorization,
document processing, retrieval and answer generation.

The backend URL is configured internally and is never entered
or managed by the end user.
"""

import httpx


class APIError(Exception):
    """Represent an error returned by the FastAPI backend."""


class APIClient:
    """HTTP client for the Enterprise Agentic AI Platform API."""

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, endpoint: str, token=None, **kwargs):
        """Send an HTTP request and return its JSON response."""

        headers = {}

        if token:
            headers["Authorization"] = f"Bearer {token}"

        try:
            response = httpx.request(
                method=method,
                url=f"{self.base_url}{endpoint}",
                headers=headers,
                timeout=300.0,
                **kwargs,
            )

            try:
                data = response.json()
            except ValueError:
                data = {}

            if not response.is_success:
                detail = data.get("detail", response.text)
                raise APIError(
                    f"HTTP {response.status_code}: {detail}"
                )

            return data

        except httpx.ConnectError as exc:
            raise APIError(
                "Cannot connect to the backend. "
                "Check that FastAPI is running."
            ) from exc

        except httpx.TimeoutException as exc:
            raise APIError(
                "The request timed out. The backend may still "
                "be processing the document."
            ) from exc

    # ---------------------------------------------------------
    # ORGANIZATION AND DEPARTMENT LOOKUPS
    # ---------------------------------------------------------

    def list_organizations(self):
        """Retrieve active organizations for the login dropdown."""

        return self._request(
            "GET",
            "/api/v1/lookups/organizations",
        )

    def list_departments(self, organization_id: str):
        """Retrieve active departments belonging to an organization."""

        return self._request(
            "GET",
            "/api/v1/lookups/departments",
            params={
                "organization_id": organization_id,
            },
        )

        # ---------------------------------------------------------
    # DEPARTMENT MANAGEMENT
    # ---------------------------------------------------------

    def list_managed_departments(self, token: str):
        """
        Retrieve all departments belonging to the authenticated
        Super Admin's organization, including inactive departments.

        Access is restricted by the backend to Super Admins.
        """

        return self._request(
            "GET",
            "/api/v1/departments",
            token=token,
        )

    def create_department(
        self,
        token: str,
        organization_id: str,
        name: str,
        description: str = "",
    ):
        """
        Create a department within the Super Admin's organization.

        The backend independently verifies organization ownership.
        """

        return self._request(
            "POST",
            "/api/v1/departments",
            token=token,
            json={
                "organization_id": organization_id,
                "name": name.strip(),
                "description": description.strip() or None,
            },
        )

    def update_department(
        self,
        token: str,
        department_id: str,
        name: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
    ):
        """
        Update an existing department.

        Supported updates:
        - Rename a department.
        - Update or clear its description.
        - Activate or deactivate a department.

        Only supplied fields are included in the PATCH request.
        """

        payload = {}

        if name is not None:
            payload["name"] = name.strip()

        if description is not None:
            payload["description"] = description.strip() or None

        if is_active is not None:
            payload["is_active"] = is_active

        if not payload:
            raise ValueError(
                "At least one department field must be provided "
                "for updating."
            )

        return self._request(
            "PATCH",
            f"/api/v1/departments/{department_id}",
            token=token,
            json=payload,
        )




    # ---------------------------------------------------------
    # TYPE MANAGEMENT
    # ---------------------------------------------------------

    def list_types(
        self,
        token: str,
        department_id: str,
        include_inactive: bool = False,
    ):
        """
        Retrieve authorized Types belonging to a department.

        By default, only active Types are returned.

        Administrators can set include_inactive=True to retrieve
        inactive Types for management and reactivation.
        """

        return self._request(
            "GET",
            "/api/v1/lookups/types",
            token=token,
            params={
                "department_id": department_id,
                "include_inactive": include_inactive,
            },
        )

    def create_type(
        self,
        token: str,
        department_id: str,
        name: str,
        description: str = "",
    ):
        """Create a Type within an authorized department."""

        return self._request(
            "POST",
            "/api/v1/lookups/types",
            token=token,
            json={
                "department_id": department_id,
                "name": name.strip(),
                "description": description.strip() or None,
            },
        )

    def update_type(
        self,
        token: str,
        type_id: str,
        name: str | None = None,
        description: str | None = None,
        is_active: bool | None = None,
    ):
        """
        Update an existing Type.

        Supported updates:
        - Rename a Type.
        - Update or clear its description.
        - Activate or deactivate a Type.

        Only supplied fields are included in the PATCH request.
        An empty description clears the existing description.
        """

        payload = {}

        if name is not None:
            payload["name"] = name.strip()

        if description is not None:
            payload["description"] = description.strip() or None

        if is_active is not None:
            payload["is_active"] = is_active

        if not payload:
            raise ValueError(
                "At least one Type field must be provided for updating."
            )

        return self._request(
            "PATCH",
            f"/api/v1/lookups/types/{type_id}",
            token=token,
            json=payload,
        )

    # ---------------------------------------------------------
    # USER MANAGEMENT
    # ---------------------------------------------------------

    def list_users(
        self,
        token: str,
        department_id: str | None = None,
    ):
        """
        Retrieve users within the authenticated administrator's scope.

        Department Admins are restricted by the backend to their own
        department. Super Admins may optionally supply a department ID.
        """

        params = {}

        if department_id:
            params["department_id"] = department_id

        return self._request(
            "GET",
            "/api/v1/users",
            token=token,
            params=params,
        )

    def create_user(
        self,
        token: str,
        full_name: str,
        email: str,
        password: str,
        role_name: str,
        department_id: str | None = None,
    ):
        """
        Create a Department User or Department Admin account.

        The backend enforces the requester's organization and
        department permissions. Super Admin accounts cannot be created.
        """

        payload = {
            "full_name": full_name.strip(),
            "email": email.strip(),
            "password": password,
            "role_name": role_name,
        }

        if department_id:
            payload["department_id"] = department_id

        return self._request(
            "POST",
            "/api/v1/users",
            token=token,
            json=payload,
        )

    def update_user(
        self,
        token: str,
        user_id: str,
        full_name: str | None = None,
        email: str | None = None,
    ):
        """
        Update a user's full name and/or email address.

        Only supplied fields are included in the PATCH request.
        """

        payload = {}

        if full_name is not None:
            payload["full_name"] = full_name.strip()

        if email is not None:
            payload["email"] = email.strip()

        if not payload:
            raise ValueError(
                "Provide at least one user profile field to update."
            )

        return self._request(
            "PATCH",
            f"/api/v1/users/{user_id}",
            token=token,
            json=payload,
        )

    def reset_user_password(
        self,
        token: str,
        user_id: str,
        new_password: str,
    ):
        """Reset a user's password through the authorized API endpoint."""

        return self._request(
            "PATCH",
            f"/api/v1/users/{user_id}/password",
            token=token,
            json={
                "new_password": new_password,
            },
        )

    def update_user_status(
        self,
        token: str,
        user_id: str,
        is_active: bool,
    ):
        """Activate or deactivate a user account."""

        return self._request(
            "PATCH",
            f"/api/v1/users/{user_id}/status",
            token=token,
            json={
                "is_active": is_active,
            },
        )

    # ---------------------------------------------------------
    # DOCUMENT MANAGEMENT
    # ---------------------------------------------------------

    def list_documents(self, token: str, type_id: str):
        """Retrieve documents under a Type with only their latest revisions."""

        return self._request(
            "GET",
            f"/api/v1/documents/by-type/{type_id}",
            token=token,
        )

    def upload_document(
        self,
        token: str,
        file_name: str,
        file_bytes: bytes,
        type_id: str,
        title: str = "",
    ):
        """Upload one PDF and register it for background processing."""

        return self._request(
            "POST",
            "/api/v1/documents/upload",
            token=token,
            data={
                "type_id": type_id,
                "title": title or file_name,
            },
            files={
                "file": (
                    file_name,
                    file_bytes,
                    "application/pdf",
                )
            },
        )

    def get_document_status(
        self,
        token: str,
        revision_id: str,
    ):
        """Retrieve the latest processing status of a document revision."""

        return self._request(
            "GET",
            f"/api/v1/documents/{revision_id}/status",
            token=token,
        )

    # ---------------------------------------------------------
    # AUTHENTICATION
    # ---------------------------------------------------------

    def login(
        self,
        organization_id: str,
        department_id: str | None,
        user_code: str,
        password: str,
    ):
        """Authenticate a user and return the JWT token."""

        return self._request(
            "POST",
            "/api/v1/auth/login",
            json={
                "organization_id": organization_id,
                "department_id": department_id,
                "user_code": user_code,
                "password": password,
            },
        )

    def get_current_user(self, token: str):
        """Retrieve the authenticated user's information and role."""

        return self._request(
            "GET",
            "/api/v1/auth/me",
            token=token,
        )

    # ---------------------------------------------------------
    # AI TROUBLESHOOTING
    # ---------------------------------------------------------

    def ask_question(
        self,
        token: str,
        query: str,
        department_id: str = "",
        type_id: str = "",
        document_id: str = "",
        revision_id: str = "",
        limit: int = 5,
    ):
        """Submit a troubleshooting question to the RAG API."""

        payload = {
            "query": query,
            "limit": limit,
        }

        optional_filters = {
            "department_id": department_id,
            "type_id": type_id,
            "document_id": document_id,
            "revision_id": revision_id,
        }

        for field, value in optional_filters.items():
            if value and value.strip():
                payload[field] = value.strip()

        return self._request(
            "POST",
            "/api/v1/chat/query",
            token=token,
            json=payload,
        )
