from fastapi import APIRouter
from app.api.endpoints.jobs import router as jobs_router
from app.api.endpoints.matching import router as matching_router
from app.api.endpoints.applications import router as applications_router

api_router = APIRouter()

# Mount jobs router: endpoints under /api/jobs
api_router.include_router(jobs_router)

# Mount matching & ranking router: endpoints under /api (e.g. /api/jobs/{id}/candidates, /api/jobs/{id}/match, /api/reindex)
api_router.include_router(matching_router)

# Mount applications & recruiter review router: endpoints under /api/applications
api_router.include_router(applications_router)
