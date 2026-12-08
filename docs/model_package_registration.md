# Python Model Package Registration (`__init__.py`)

**Project:** Enterprise Agentic AI Platform\
**Related file:** `app/models/__init__.py`\
**Documentation location:** `docs/model_package_registration.md`

## 1. Purpose

The `app/models/` directory contains the SQLAlchemy ORM model modules
used by the application.

The `__init__.py` file provides a central package entry point. In this
project, it imports all model classes so that importing `app.models`
also imports each model module.

This is important because SQLAlchemy registers a model's table with the
shared `Base.metadata` when the Python module defining that model is
imported.

Alembic uses this metadata to discover the application's tables when
generating migrations.

**Important:** `__init__.py` does not create PostgreSQL tables, connect
to the database, or run migrations. It imports Python model definitions
and makes their table metadata available.

## 2. Project model files

  Python module            Model class          Database table
  ------------------------ -------------------- ----------------------
  `organization.py`        `Organization`       `organizations`
  `department.py`          `Department`         `departments`
  `role.py`                `Role`               `roles`
  `user.py`                `User`               `users`
  `type.py`                `Type`               `types`
  `document.py`            `Document`           `documents`
  `document_revision.py`   `DocumentRevision`   `document_revisions`

All seven models inherit from the shared declarative `Base` defined in
`app/database/base.py`.

## 3. Contents of `app/models/__init__.py`

The file should contain:

``` python
"""
Central registration of all SQLAlchemy ORM models.

Importing this package registers all model tables
with the shared SQLAlchemy Base metadata.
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
```

## 4. How the imports work

For example:

``` python
from app.models.organization import Organization
```

imports the `Organization` class from `organization.py`.

When Python imports a model module, the module's class definition is
evaluated. Because the model inherits from the shared SQLAlchemy `Base`,
SQLAlchemy registers its table in `Base.metadata`.

The same process happens for each of the seven model imports.

As a result, another module can use one package import:

``` python
import app.models
```

That import executes the imports in `app/models/__init__.py`, loading
all seven model modules and registering their table definitions.

## 5. What does `__all__` do?

The `__all__` list declares the names that the package intends to expose
for wildcard imports, for example:

``` python
from app.models import *
```

It also serves as a clear list of the model classes provided by this
package.

**Important distinction:** `__all__` does not register SQLAlchemy
tables. The explicit imports above it load the model modules; those
imports perform the registration.

In normal application code, prefer explicit imports, such as:

``` python
from app.models import Organization, Department, User
```

This makes dependencies clear and avoids wildcard imports.

## 6. Why Alembic needs this file

Alembic's migration environment will import the model package and use
the shared metadata:

``` python
from app.database.base import Base
import app.models

target_metadata = Base.metadata
```

The `import app.models` statement ensures that all seven model modules
have been loaded before Alembic reads `Base.metadata`.

If model modules are not imported, their tables may not be present in
the metadata at autogeneration time. Alembic could therefore generate an
incomplete migration.

The model package import and `target_metadata` configuration work
together:

1.  `import app.models` loads all seven model modules.
2.  Each model registers its table with the shared `Base.metadata`.
3.  `target_metadata = Base.metadata` gives Alembic access to those
    table definitions.
4.  Alembic compares the metadata with the database schema when
    autogeneration is run.

## 7. Verify model registration

Run this command from the project root while the project's virtual
environment is activated:

``` powershell
python -c "import app.models; from app.database.base import Base; print('Model package imported successfully'); print('Registered tables:', sorted(Base.metadata.tables.keys()))"
```

Expected table list:

``` text
['departments', 'document_revisions', 'documents', 'organizations', 'roles', 'types', 'users']
```

This verifies that importing `app.models` registers all seven table
definitions in the current Python process.

It does **not** verify that the tables already exist in PostgreSQL. That
will be verified after applying the Alembic migration.

## 8. Design and maintenance rules

-   Keep all SQLAlchemy ORM model classes in their respective modules
    under `app/models/`.
-   Import every model module from `app/models/__init__.py` so the
    package provides complete model registration.
-   When adding a new ORM model, add its import and class name to
    `__all__`.
-   Continue using the shared `Base` from `app/database/base.py`.
-   Do not create a generic `Machine` model. The generic
    cross-department entity is `Type`; Maintenance machine records are
    represented by `Type` rows.
-   Do not assume that importing models creates or updates PostgreSQL
    tables. Use Alembic migrations for database schema changes.

## 9. Implementation status

  Activity                                    Status
  ------------------------------------------- ----------------------
  Seven ORM model modules created             Completed
  Model relationships verified                Completed
  `app/models/__init__.py` created            Pending confirmation
  Central model registration verified         Pending
  Alembic configured to use `Base.metadata`   Pending
  Initial database migration generated        Pending

**Current checkpoint:** The seven model modules and their relationships
have already passed verification. The next implementation action is to
create `app/models/__init__.py`, then run the verification command in
Section 7.

------------------------------------------------------------------------

**Document maintenance:** Update the implementation status as these
steps are completed. Keep this guide aligned with the actual project
files and configuration.
