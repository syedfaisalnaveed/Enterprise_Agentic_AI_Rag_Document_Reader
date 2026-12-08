
"""
Central registration of all SQLAlchemy ORM models.

Importing this package registers all model tables
with the shared SQLAlchemy Base metadata.

Its complete details in docs/model_package_registration.md file i.e. purpose of each line


"""

from app.models.organization import Organization
from app.models.department import Department
from app.models.role import Role
from app.models.user import User
from app.models.type import Type
from app.models.document import Document
from app.models.document_revision import DocumentRevision


__all__ = [
    "Organization",
    "Department",
    "Role",
    "User",
    "Type",
    "Document",
    "DocumentRevision",
]
