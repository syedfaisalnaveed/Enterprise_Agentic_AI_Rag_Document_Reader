# Purpose: This file will define one shared SQLAlchemy base class. All database models (Organization, Department, User, Machine, Document, etc.) will inherit from it.

from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    """
    Shared declarative base for all application database models.

    Every SQLAlchemy ORM model will inherit from this class.
    Alembic will use Base.metadata to discover database tables
    when generating migrations.
    """

    pass        # pass is a python keyword that means do nothing

