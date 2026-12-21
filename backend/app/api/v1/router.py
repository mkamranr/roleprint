from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.ai.router import admin_router as ai_admin_router
from app.modules.ai.router import router as ai_router
from app.modules.applications.router import router as applications_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.documents.router import router as documents_router
from app.modules.identity.router import auth_router, me_router
from app.modules.countries.router import router as countries_router
from app.modules.coverletters.router import router as coverletters_router
from app.modules.imports.router import router as imports_router
from app.modules.jobmatch.router import router as jobmatch_router
from app.modules.profiles.router import router as profiles_router
from app.modules.quality.router import router as quality_router
from app.modules.resumes.router import router as resumes_router
from app.modules.templates.router import router as templates_router

api_router = APIRouter(prefix="/api/v1")
for r in (
    auth_router,
    me_router,
    dashboard_router,
    profiles_router,
    imports_router,
    jobmatch_router,
    countries_router,
    resumes_router,
    quality_router,
    documents_router,
    templates_router,
    applications_router,
    coverletters_router,
    ai_router,
    admin_router,
    ai_admin_router,
):
    api_router.include_router(r)
