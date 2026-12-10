from fastapi import APIRouter

from app.core.deps import DbSession
from app.schemas.bundle import BundleOfferPublic
from app.services import bundle_service

router = APIRouter(prefix="/bundles", tags=["Bundles"])


@router.get("", response_model=list[BundleOfferPublic])
async def list_bundles(db: DbSession):
    return await bundle_service.list_public(db)


@router.get("/{slug}", response_model=BundleOfferPublic)
async def get_bundle(slug: str, db: DbSession):
    return await bundle_service.get_public(db, slug)
