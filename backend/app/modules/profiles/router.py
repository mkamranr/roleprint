
import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.profiles import service
from app.modules.profiles.schemas import DeleteSelectedIn, ProfileImportIn, ProfilePatch, ReorderIn

router = APIRouter(prefix="/profile", tags=["career-profile"])


@router.get("")
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.full_profile(db, user.id)


@router.patch("")
def patch_profile(body: ProfilePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.patch_profile(db, user.id, body)


@router.get("/export")
def export_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.export_profile_json(db, user.id)


@router.post("/import")
def import_profile(body: ProfileImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.import_profile_json(db, user.id, body)


def _register(kind: service.EntryKind) -> None:
    """Register typed CRUD routes for one entry kind (keeps OpenAPI schemas precise)."""
    Schema = kind.schema  # noqa: N806

    def create(body: Schema, user: User = Depends(current_user), db: Session = Depends(get_db)):  # type: ignore[valid-type]
        return service.create_entry(db, user.id, kind, body)

    def update(
        entry_id: uuid.UUID, body: Schema, user: User = Depends(current_user), db: Session = Depends(get_db)  # type: ignore[valid-type]
    ):
        return service.update_entry(db, user.id, kind, entry_id, body)

    def delete(entry_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
        service.delete_entry(db, user.id, kind, entry_id)

    def reorder(body: ReorderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
        return service.reorder(db, user.id, kind, body.ids)

    router.add_api_route(
        f"/{kind.key}", create, methods=["POST"], status_code=status.HTTP_201_CREATED,
        name=f"create_{kind.key}",
    )
    router.add_api_route(f"/{kind.key}/reorder", reorder, methods=["POST"], name=f"reorder_{kind.key}")
    if kind.key in service.BULK_DELETE_KINDS:
        def delete_selected(body: DeleteSelectedIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
            return {"removed": service.delete_selected(db, user.id, kind, body.ids)}

        router.add_api_route(f"/{kind.key}/delete-selected", delete_selected, methods=["POST"],
                             name=f"delete_selected_{kind.key}")
    router.add_api_route(f"/{kind.key}/{{entry_id}}", update, methods=["PATCH"], name=f"update_{kind.key}")
    router.add_api_route(
        f"/{kind.key}/{{entry_id}}", delete, methods=["DELETE"], status_code=status.HTTP_204_NO_CONTENT,
        name=f"delete_{kind.key}",
    )


for _kind in service.KINDS.values():
    _register(_kind)
