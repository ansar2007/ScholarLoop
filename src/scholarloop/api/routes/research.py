"""Research agent route exposing `POST /research`."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from scholarloop.agent.loop import ScholarLoopAgent
from scholarloop.api.dependencies import (
    extract_safe_error_info,
    get_agent,
    is_missing_gemini_credentials,
)
from scholarloop.api.models import AgentRunResult, ResearchRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/research", tags=["research"])


@router.post("", response_model=AgentRunResult)
def run_research(
    payload: ResearchRequest,
    agent: ScholarLoopAgent = Depends(get_agent),
) -> AgentRunResult:
    """Invoke the bounded ScholarLoop research agent for a goal."""
    try:
        return agent.run(payload.goal)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        exc_class, upstream_status = extract_safe_error_info(exc)
        if is_missing_gemini_credentials(exc):
            logger.warning(
                "Research agent unavailable: category=%s exc_class=%s upstream_status=%s",
                "missing_credentials",
                exc_class,
                upstream_status,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini API credentials are not configured on the server.",
            ) from exc
        logger.warning(
            "Research agent failed: category=%s exc_class=%s upstream_status=%s",
            "upstream_agent_error",
            exc_class,
            upstream_status,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Research agent execution failed due to an upstream service error.",
        ) from exc
