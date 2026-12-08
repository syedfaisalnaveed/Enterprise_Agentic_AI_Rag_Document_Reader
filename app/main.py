"""
Main application entry point.

Purpose:
- Create and configure the FastAPI application.
- Load application metadata from central settings.
- Register the API routers.
- Initialize shared RAG and document-processing services.
- Make shared services available to API endpoints.
- Release shared resources during application shutdown.

Application startup:
1. Initialize RetrievalService.
2. Initialize RAGAnswerGenerator.
3. Build the LangGraph RAG workflow.
4. Initialize the shared DocumentWorker.
5. Store shared services in app.state.

Application shutdown:
1. Close the retrieval service.
2. Release shared application references.

Important:
Shared services are initialized once per application process,
not separately for every incoming request.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agents.answer_generator import RAGAnswerGenerator
from app.agents.graph import build_rag_graph
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.departments import router as departments_router
from app.api.health import router as health_router
from app.api.lookups import router as lookups_router
from app.api.users import router as users_router
from app.core.config import settings
from app.services.retrieval import RetrievalService
from app.workers.document_worker import DocumentWorker


# ---------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# Application lifespan
# ---------------------------------------------------------

@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage shared application resources.

    Startup:
        Initialize the retrieval service, answer generator,
        RAG workflow, and document worker.

    Shutdown:
        Close the retrieval service and release shared references.
    """

    retrieval_service: RetrievalService | None = None

    try:
        logger.info("Initializing application services.")

        # Step 1: Initialize the shared retrieval service.
        retrieval_service = RetrievalService()

        # Step 2: Initialize the local Ollama answer generator.
        answer_generator = RAGAnswerGenerator()

        # Step 3: Build the shared LangGraph RAG workflow.
        rag_graph = build_rag_graph(
            retrieval_service=retrieval_service,
            answer_generator=answer_generator,
        )

        # Step 4: Initialize one shared document-processing worker.
        document_worker = DocumentWorker(
            vector_store=retrieval_service.vector_store
        )

        # Step 5: Make shared services available to API routes.
        application.state.rag_graph = rag_graph
        application.state.retrieval_service = retrieval_service
        application.state.answer_generator = answer_generator
        application.state.document_worker = document_worker

        logger.info("Application services initialized successfully.")

        yield

    finally:
        # Close retrieval resources during application shutdown.
        if retrieval_service is not None:
            logger.info("Closing the RAG retrieval service.")
            retrieval_service.close()

        # Release shared application references.
        application.state.rag_graph = None
        application.state.retrieval_service = None
        application.state.answer_generator = None
        application.state.document_worker = None

        logger.info("Application shutdown cleanup completed.")


# ---------------------------------------------------------
# FastAPI application configuration
# ---------------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    description=(
        "An enterprise platform for document-based "
        "industrial troubleshooting using agentic AI and RAG."
    ),
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
)


# ---------------------------------------------------------
# API router registration
# ---------------------------------------------------------

# Authentication and JWT login endpoints.
app.include_router(
    auth_router,
    prefix=settings.api_v1_prefix,
)

# Department Management endpoints (Super Admin only).
app.include_router(
    departments_router,
    prefix=settings.api_v1_prefix,
)

# Health-related endpoints.
app.include_router(
    health_router,
    prefix=settings.api_v1_prefix,
)

# RAG chat and document question-answering endpoints.
app.include_router(
    chat_router,
    prefix=settings.api_v1_prefix,
)

# Document upload and management endpoints.
app.include_router(
    documents_router,
    prefix=settings.api_v1_prefix,
)

# Organization and department lookup endpoints.
app.include_router(
    lookups_router,
    prefix=settings.api_v1_prefix,
)

# User Management endpoints.
app.include_router(
    users_router,
    prefix=settings.api_v1_prefix,
)


# ---------------------------------------------------------
# Root endpoint
# ---------------------------------------------------------

@app.get(
    "/",
    tags=["General"],
    summary="API welcome endpoint",
)
async def root() -> dict[str, str]:
    """
    Return basic information about the backend API.
    """

    return {
        "message": "Enterprise Agentic AI Platform API is running.",
        "documentation": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
    }


# ---------------------------------------------------------
# Current API endpoints
# ---------------------------------------------------------
#
# Method    Endpoint                                  Purpose
# ---------------------------------------------------------
# GET       /                                         API welcome response
# GET       /api/v1/health                            API health check
# POST      /api/v1/auth/login                        User authentication
# POST      /api/v1/chat/query                        RAG troubleshooting query
# POST      /api/v1/documents/upload                  PDF document upload
# GET       /api/v1/lookups/organizations             Active organizations
# GET       /api/v1/lookups/departments               Active organization departments
# GET       /api/v1/users                             List authorized users
# POST      /api/v1/users                             Create a user
# PATCH     /api/v1/users/{user_id}                   Update user name/email
# PATCH     /api/v1/users/{user_id}/password          Reset user password
# PATCH     /api/v1/users/{user_id}/status            Activate/deactivate user
#
# ---------------------------------------------------------
