
"""
Department API schemas.

Purpose:
Validate department information used by the administration interface.
Each department belongs to an existing Organization.

Department codes are generated automatically by the database.
Users must never provide or modify department codes manually.
"""

from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class DepartmentCreate(BaseModel):
    """Data required to create a department."""

    organization_id: UUID

    name: str = Field(
        min_length=2,
        max_length=150,
        description="Name of the department",
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )


class DepartmentUpdate(BaseModel):
    """Fields that an authorized administrator may update."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
        description="Updated department name",
    )

    description: str | None = Field(
        default=None,
        max_length=500,
        description="Updated department description",
    )

    is_active: bool | None = Field(
        default=None,
        description="Whether the department is active",
    )

    @model_validator(mode="after")
    def validate_at_least_one_field(self):
        """Reject empty update requests."""

        if not self.model_fields_set:
            raise ValueError(
                "At least one department field must be provided."
            )

        return self


class DepartmentResponse(BaseModel):
    """Department data returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    organization_id: UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
