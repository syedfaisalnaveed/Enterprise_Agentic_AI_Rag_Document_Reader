# Database Model Structure

This directory contains the SQLAlchemy ORM models for the Enterprise
Agentic AI Platform.

Each primary model has its own Python file. This keeps the database
layer modular, readable, and easier to extend as additional departments
and features are introduced.

## Directory Hierarchy

``` text
app/
└── models/
    ├── __init__.py
    ├── model.md
    ├── organization.py
    ├── department.py
    ├── role.py
    ├── user.py
    ├── type.py
    ├── document.py
    ├── document_revision.py
    └── ...
```

## Model-to-Table Mapping

  ---------------------------------------------------------------------------------------
  Python file              SQLAlchemy model     PostgreSQL table       Responsibility
  ------------------------ -------------------- ---------------------- ------------------
  `organization.py`        `Organization`       `organizations`        Represents the
                                                                       company using this
                                                                       platform
                                                                       installation.

  `department.py`          `Department`         `departments`          Represents a
                                                                       configurable
                                                                       department within
                                                                       an organization.

  `role.py`                `Role`               `roles`                Defines Super
                                                                       Admin, Department
                                                                       Admin, and
                                                                       Department User
                                                                       roles.

  `user.py`                `User`               `users`                Stores all
                                                                       platform users in
                                                                       one table;
                                                                       `role_id`
                                                                       identifies each
                                                                       user's role.

  `type.py`                `Type`               `types`                Generic
                                                                       document-bearing
                                                                       entity within a
                                                                       department. In
                                                                       Maintenance, Type
                                                                       records represent
                                                                       individual
                                                                       machines.

  `document.py`            `Document`           `documents`            Stores the logical
                                                                       identity and
                                                                       metadata of a
                                                                       document
                                                                       associated with a
                                                                       Type.

  `document_revision.py`   `DocumentRevision`   `document_revisions`   Stores each file
                                                                       revision,
                                                                       including revision
                                                                       number, hash,
                                                                       storage path, and
                                                                       processing status.
  ---------------------------------------------------------------------------------------

Additional models may be added as the platform develops. Each new
primary model should normally have its own Python file.

## Entity Relationship Hierarchy

``` text
Organization
    |
    ├── Departments
    │      |
    │      └── Types
    │             |
    │             └── Documents
    │                    |
    │                    └── Document Revisions
    │
    └── Users
           |
           └── Role
```

### Document and Revision Relationship

A `Document` represents the logical identity of a file associated with a
Type. A `DocumentRevision` represents a particular stored version of
that file.

``` text
Type: CNC Machine 01
    |
    └── Document: Operating Manual
           |
           ├── Revision 1
           ├── Revision 2
           └── Revision 3
```

Replacing or modifying a document creates a new revision. Earlier
revisions are retained so that document history is not lost.

## Important Design Rules

1.  An organization can have multiple departments.
2.  A department belongs to one organization.
3.  A department can have multiple Types.
4.  A Type belongs to one department.
5.  Documents are associated with Types through `type_id`.
6.  Type is a generic platform concept used across all departments.
7.  In the Maintenance department, Type records represent individual
    machines. Machine names and identifiers are stored as Type records;
    there is no generic `Machine` model.
8.  A Type can have multiple documents.
9.  A Document can have multiple Document Revisions.
10. Each revision belongs to one Document and has a unique revision
    number within that Document.
11. Replacing a document creates a new revision rather than overwriting
    the previous revision.
12. The SHA-256 file hash can help detect changed or duplicate file
    content.
13. Processing status is tracked per revision so ingestion and
    reprocessing can be monitored independently.
14. All three user roles are stored in the same `users` table. The
    user's `role_id` identifies the assigned role.
15. Super Admin users are organization-wide and may have no department
    assignment. Department Admin and Department User accounts are
    assigned to a department.
16. Department-level access must be enforced by application
    authorization logic, not merely by filtering data in the user
    interface.

## Maintenance Example

``` text
Organization
└── Maintenance
    ├── Type: CNC Machine 01
    │   ├── Document: Operating Manual
    │   │   ├── Revision 1
    │   │   └── Revision 2
    │   └── Document: Electrical Diagram
    │       └── Revision 1
    │
    └── Type: Hydraulic Press 02
        └── Document: Service Manual
            ├── Revision 1
            └── Revision 2
```

Other departments use the same `Type`, `Document`, and
`DocumentRevision` structure with their own relevant entity names and
records.

## File Organization Principle

Keep each primary SQLAlchemy model in its own module. Shared database
configuration and the declarative base belong in the `app/database/`
package. Model registration and imports can be centralized in
`app/models/__init__.py` as the model set grows.

## Current Model Implementation Status

The model files currently created in this directory are:

-   `organization.py`
-   `department.py`
-   `role.py`
-   `user.py`
-   `type.py`
-   `document.py`
-   `document_revision.py`

The database tables are registered with SQLAlchemy metadata when all
model modules are imported into the same Python process. Database
migrations are a separate step and are required before these model
definitions create or modify tables in PostgreSQL.

### To verify all 7 models and their .py files with tables run following command

> python -c "from sqlalchemy.orm import configure_mappers; from app.models.organization import Organization; from app.models.department import Department; from app.models.role import Role; from app.models.user import User; from app.models.type import Type; from app.models.document import Document; from app.models.document_revision import DocumentRevision; from app.database.base import Base; configure_mappers(); print('All models and relationships verified successfully'); print('Registered tables:', sorted(Base.metadata.tables.keys()))"

Output:
All models and relationships verified successfully
Registered tables: ['departments', 'document_revisions', 'documents', 'organizations', 'roles', 'types', 'users']

### To verify all models relationship with each other

> python -c "from sqlalchemy.orm import configure_mappers; from app.models.organization import Organization; from app.models.department import Department; from app.models.role import Role; from app.models.user import User; from app.models.type import Type; from app.models.document import Document; from app.models.document_revision import DocumentRevision; from app.database.base import Base; configure_mappers(); print('All models and relationships verified successfully'); print('Registered tables:', sorted(Base.metadata.tables.keys()))"

Output:
All models and relationships verified successfully
Registered tables: ['departments', 'document_revisions', 'documents', 'organizations', 'roles', 'types', 'users']