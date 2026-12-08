"""
Purpose: This file defines the data accepted when creating an Organization and the data returned by the API.

It uses Pydantic to validate incoming data before it reaches the database.

Understand the two schemas below:
---------------------                   --------------------------------------------------------------
Schema	                                Purpose
---------------------                   --------------------------------------------------------------
OrganizationCreate	                    Validates the name entered in the interface.
OrganizationResponse	                Defines the organization details returned from PostgreSQL.

from_attributes=True allows Pydantic to read values directly from SQLAlchemy model objects.
====================
Organization Schema
====================
Field	            Remarks
-----------         -------------------------------------------
id	                Unique internal Organization identifier (UUID).
code	            Human-readable Organization code, e.g. ORG-101.
name	            Name of the organization.
is_active	        Indicates whether the organization is active.
created_at	        Date and time the organization was created.

"""



from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    """Data required to create an organization."""

    name: str = Field(
        min_length=2,
        max_length=200,
        description="Name of the organization",
    )


class OrganizationResponse(BaseModel):
    """Organization data returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime

"""
************************************
VERIFY WHILE RUNNING ON TEST COMMAND
====================================
> python -c "from app.schemas.organization import OrganizationCreate, OrganizationResponse; from uuid import uuid4; from datetime import datetime, timezone; item = OrganizationCreate(name='Atomcamp Demo'); response = OrganizationResponse(id=uuid4(), code='ORG-101', name=item.name, is_active=True, created_at=datetime.now(timezone.utc)); print('Organization schemas: OK'); print(response.model_dump())"
Organization schemas: OK
{'id': UUID('28366bf4-03d4-47fa-abd8-5ec6e0059382'), 'code': 'ORG-101', 'name': 'Atomcamp Demo', 'is_active': True, 'created_at': datetime.datetime(2026, 12, 2, 7, 56, 9, 519421, tzinfo=datetime.timezone.utc)}


"""