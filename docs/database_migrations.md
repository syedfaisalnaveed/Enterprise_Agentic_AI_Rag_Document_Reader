# Database Migration Guide

**Project:** Enterprise Agentic AI Platform\
**Location:**
`E:\Enterprise_Agentic_AI_Platform\docs\database_migrations.md`

Alembic is a lightweight database migration tool for Python used with the SQLAlchemy toolkit to manage and version database schema changes over time
## 1. Purpose

After creating and verifying SQLAlchemy ORM models, the next development
phase is database migration.

SQLAlchemy models define the database structure in Python. However,
defining models does not automatically create or update tables in
PostgreSQL.

We use **Alembic** to manage these changes.

Alembic provides: - Creation of database tables from SQLAlchemy
models. - Version-controlled database schema changes. - Automatic
generation of migration scripts. - Controlled application of
migrations. - Ability to upgrade or downgrade database versions. - A
record of database structure changes throughout the project.

## 2. Current database models

The following seven models have been created and verified:

  Python file              PostgreSQL table
  ------------------------ ----------------------
  `organization.py`        `organizations`
  `department.py`          `departments`
  `role.py`                `roles`
  `user.py`                `users`
  `type.py`                `types`
  `document.py`            `documents`
  `document_revision.py`   `document_revisions`

SQLAlchemy relationship verification passed.

**Important:** Model verification does not mean the PostgreSQL tables
have been created. Database migration is still pending.

## 3. Migration workflow

The standard process is:

1.  Inspect existing Alembic configuration.
2.  Create the Alembic migration environment if it does not exist.
3.  Register all SQLAlchemy models with Alembic.
4.  Configure the database connection.
5.  Generate an initial migration.
6.  Review the generated migration script.
7.  Apply the migration to PostgreSQL.
8.  Verify the actual database tables.
9.  Record the migration status.

## 4. Initial inspection commands

Run these commands from the project root:

``` powershell
Get-ChildItem -Force

Test-Path .\alembic.ini
Test-Path .\alembic
Test-Path .\app\models\__init__.py
```

These commands establish whether the Alembic configuration, migration
directory, and model registration file already exist.

Inspect existing files before modifying them.

## 5. Initialize Alembic

If Alembic has not already been initialized:

``` powershell
alembic init alembic
```

This creates: - `alembic.ini` --- main Alembic configuration. -
`alembic/` --- migration environment. - `alembic/env.py` --- migration
configuration and model metadata registration. - `alembic/versions/` ---
generated migration scripts. - `alembic/script.py.mako` --- migration
script template.

Do not run initialization again if the environment already exists.

## 6. Register SQLAlchemy models

Alembic must know about every SQLAlchemy model before it can detect
database schema changes.

Create or update:

`app/models/__init__.py`

Import all seven models into this file so they are registered with the
shared SQLAlchemy metadata.

In `alembic/env.py`, import: - `Base` from `app.database.base` - The
models package from `app.models`

Configure:

``` python
target_metadata = Base.metadata
```

This allows Alembic to compare the SQLAlchemy model definitions against
the existing PostgreSQL database schema.

## 7. Configure the database connection

The project database URL is maintained in `.env`.

Alembic should use the application's existing configuration rather than
storing database credentials directly in `alembic.ini`.

Keep credentials out of source control.

## 8. Generate the initial migration

Once model registration and database configuration are complete:

``` powershell
alembic revision --autogenerate -m "create initial schema"
```

This generates a migration script under:

`alembic/versions/`

The script should contain the operations required to create the seven
tables and their associated constraints and indexes.

**Important:** Autogeneration is not guaranteed to be perfect. Review
the migration script before applying it.

## 9. Apply the migration

Run:

``` powershell
alembic upgrade head
```

This applies all pending migrations to the configured PostgreSQL
database.

Expected result: the seven application tables should exist in
PostgreSQL.

## 10. Verify migration status

Check the currently applied migration:

``` powershell
alembic current
```

View migration history:

``` powershell
alembic history
```

The current database revision should match the latest migration
revision.

## 11. Verify PostgreSQL tables

Connect to PostgreSQL:

``` powershell
psql -U enterprise_ai_app -d enterprise_ai
```

Then execute:

``` sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

Expected application tables: - departments - document_revisions -
documents - organizations - roles - types - users

Alembic may also create its own `alembic_version` table to track the
current migration revision.

Exit PostgreSQL:

``` sql
\q
```

## 12. Future database schema changes

Whenever a model is changed or a new model is added, follow this
process:

**Step 1 --- Update the SQLAlchemy model.**

**Step 2 --- Generate a migration:**

``` powershell
alembic revision --autogenerate -m "describe schema change"
```

**Step 3 --- Review the generated migration.**

**Step 4 --- Apply it:**

``` powershell
alembic upgrade head
```

**Step 5 --- Verify the database and migration status.**

Never assume changing a Python model automatically changes an existing
PostgreSQL table.

## 13. Useful Alembic commands

  ------------------------------------------------------------------------------------
  Command                                          Purpose
  ------------------------------------------------ -----------------------------------
  `alembic current`                                Show current database revision

  `alembic history`                                Show migration history

  `alembic heads`                                  Show latest migration heads

  `alembic upgrade head`                           Apply all pending migrations

  `alembic downgrade -1`                           Revert one migration

  `alembic revision --autogenerate -m "message"`   Generate migration from model
                                                   changes

  `alembic check`                                  Check for model changes not
                                                   represented by migrations
  ------------------------------------------------------------------------------------

Use downgrade commands carefully, especially when migrations may remove
data.

## 14. Project-specific design rules

-   All seven existing models must use the shared `Base` class.
-   Maintain the generic `Type` architecture.
-   Do not introduce a generic `Machine` model.
-   Documents must reference `types` through `type_id`.
-   Document revisions must remain associated with their parent
    documents.
-   Preserve existing database records when applying future schema
    changes.
-   Review migration scripts before applying them.
-   Keep `.env` and database credentials private.
-   Back up important data before risky schema changes.

## 15. Implementation status

  Activity                               Status
  -------------------------------------- -----------
  Seven SQLAlchemy models created        Completed
  Model relationships verified           Completed
  Alembic environment inspection         Pending
  Alembic initialization/configuration   Pending
  Model registration for migrations      Pending
  Initial migration generation           Pending
  Migration script review                Pending
  Migration applied to PostgreSQL        Pending
  Actual database tables verified        Pending

**Current project checkpoint:** Database models and their relationships
are verified. The next action is to inspect existing Alembic files
before configuring or initializing the migration environment.

------------------------------------------------------------------------

**Document maintenance:** Update the implementation status as each
migration activity is completed. Keep this guide aligned with the actual
commands, files, and configuration used in the project.
