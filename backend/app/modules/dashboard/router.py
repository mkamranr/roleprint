from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.applications.models import Application
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.profiles.service import full_profile
from app.modules.resumes.service import list_resumes, summary_out

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

ACTIVE = ("planned", "applied", "in_review", "shortlisted", "interview", "offer")


@router.get("")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = full_profile(db, user.id)
    resumes = list_resumes(db, user.id, "active")
    apps = list(db.scalars(
        select(Application)
        .where(Application.owner_id == user.id, Application.status.in_(ACTIVE))
        .order_by(Application.updated_at.desc())
        .limit(5)
    ))
    return {
        "greeting_name": (profile["profile"]["full_name"] or user.full_name or "").split(" ")[0],
        "completeness": profile["completeness"],
        "counts": {
            "resumes": len(resumes),
            "experiences": len(profile["experiences"]),
            "skills": len(profile["skills"]),
            "active_applications": len(apps),
        },
        "recent_resumes": [summary_out(r) for r in resumes[:5]],
        "active_applications": [
            {"id": a.id, "company": a.company, "role": a.role, "status": a.status, "updated_at": a.updated_at}
            for a in apps
        ],
    }
