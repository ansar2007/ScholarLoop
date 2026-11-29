"""FastAPI route modules for the ScholarLoop API facade."""

from scholarloop.api.routes.library import router as library_router
from scholarloop.api.routes.monitoring import router as monitoring_router
from scholarloop.api.routes.papers import router as papers_router
from scholarloop.api.routes.research import router as research_router

__all__ = [
    "library_router",
    "monitoring_router",
    "papers_router",
    "research_router",
]
