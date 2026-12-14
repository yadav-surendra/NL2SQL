
import logging
from time import perf_counter

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from schemas.query import QueryRequest, QueryResponse
from services.sql_pipeline import process_question


logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health")
def health_check():
    """Check whether the NL2SQL API is running."""

    return {
        "status": "healthy",
        "message": "NL2SQL API is running."
    }


@router.post(
    "/query",
    response_model=QueryResponse,
    responses={
        400: {"description": "Unsafe request rejected"},
        422: {"description": "SQL validation failed or invalid request"},
        500: {"description": "Internal processing or database error"},
    }
)
def execute_natural_language_query(request: QueryRequest):
    """
    Convert a natural language question into SQL
    and return the database results.
    """

    start_time = perf_counter()

    try:
        result = process_question(request.question)

        processing_time = round(perf_counter() - start_time, 4)
        result["processing_time_seconds"] = processing_time

        # Successful query
        if result.get("success"):
            return result

        message = result.get("message", "")

        # Unsafe request
        if message.startswith("Request rejected:"):
            status_code = 400

        # SQL validation failure
        elif message.startswith("SQL validation failed:"):
            status_code = 422

        # Other pipeline or database failures
        else:
            status_code = 500
            logger.error("NL2SQL processing failed: %s", message)

            result["message"] = (
                "The query could not be completed due to an internal error."
            )

        return JSONResponse(
            status_code=status_code,
            content=result
        )

    except Exception:
        logger.exception("Unexpected API error.")

        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )
