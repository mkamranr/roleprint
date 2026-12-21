from fastapi import APIRouter

from app.core.exceptions import NotFound
from app.modules.countries.catalog import COUNTRY_PACKS, get_pack

router = APIRouter(prefix="/countries", tags=["countries"])


@router.get("")
def list_countries():
    return COUNTRY_PACKS


@router.get("/{code}")
def get_country(code: str):
    pack = get_pack(code)
    if pack is None:
        raise NotFound("Country pack not found.")
    return pack
