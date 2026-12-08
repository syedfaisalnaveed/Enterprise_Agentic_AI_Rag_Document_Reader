
"""
Type API schemas.

TypeCreate validates Type creation input.
TypeUpdate validates partial updates to an existing Type.
TypeResponse defines the data returned by the API.

===========
Type Schema
===========
Field          Remarks
---------      -------------------------------------
id             Unique internal Type identifier (UUID).
code           Human-readable Type code, e.g. TYP-101.
department_id  Identifies the parent department.
name           Name of the document-bearing entity.
description    Optional description of the entity.
is_active      Indicates whether the Type is active.
created_at     Date and time the Type was created.
"""

from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class TypeCreate(BaseModel):
    """Data required to create a Type."""

    department_id: UUID

    name: str = Field(
        min_length=2,
        max_length=200,
        description="Name of the document-bearing entity",
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        """Remove unnecessary whitespace from the Type name."""

        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value):
        """Normalize optional Type descriptions."""

        if isinstance(value, str):
            return value.strip() or None

        return value


class TypeUpdate(BaseModel):
    """Fields that can be updated on an existing Type."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=200,
        description="Updated Type name",
    )

    description: str | None = Field(
        default=None,
        max_length=500,
        description="Updated Type description",
    )

    is_active: bool | None = Field(
        default=None,
        description="Activate or deactivate the Type",
    )

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        """Remove unnecessary whitespace from the Type name."""

        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value):
        """Normalize optional Type descriptions."""

        if isinstance(value, str):
            return value.strip() or None

        return value

    @model_validator(mode="after")
    def validate_update_fields(self):
        """Ensure that the update contains valid changes."""

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided for Type updates."
            )

        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Type name cannot be null.")

        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be null.")

        return self


class TypeResponse(BaseModel):
    """Type data returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    department_id: UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
