from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.templates.service import list_templates

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("")
def get_templates(db: Session = Depends(get_db)):
    """Public template catalogue (no private data)."""
    return list_templates(db)
