
"""
API health-check endpoint.

PURPOSE:
Confirm that the FastAPI application is responding.

HOW IT WORKS:
1. APIRouter groups related API endpoints.
2. The health_check function handles GET requests.
3. The function returns a JSON response.

ENDPOINT:
GET /api/v1/health

IMPORTANT:
This endpoint checks API availability only.
It does not verify PostgreSQL, Qdrant, or Ollama.
"""

from fastapi import APIRouter


# Router for application health-related endpoints.
router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API health")
async def health_check() -> dict[str, str]:
    """
    Return the operational status of the API application.

    Returns:
        A simple status response confirming that the API is running.
    """

    return {
        "status": "healthy",
        "service": "Enterprise Agentic AI Platform API",
    }
