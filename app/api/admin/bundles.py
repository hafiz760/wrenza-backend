from fastapi import APIRouter

from app.core.deps import AdminUser, DbSession
from app.schemas.bundle import BundleOfferCreate, BundleOfferOut, BundleOfferUpdate
from app.services import bundle_service

router = APIRouter(prefix="/bundles", tags=["Admin - Bundles"])


@router.get("", response_model=list[BundleOfferOut])
async def list_bundles(db: DbSession, admin: AdminUser):
    return await bundle_service.list_admin(db)


@router.post("", response_model=BundleOfferOut)
async def create_bundle(data: BundleOfferCreate, admin: AdminUser, db: DbSession):
    return await bundle_service.create(db, data)


@router.put("/{offer_id}", response_model=BundleOfferOut)
async def update_bundle(offer_id: str, data: BundleOfferUpdate, admin: AdminUser, db: DbSession):
    return await bundle_service.update(db, offer_id, data)


@router.delete("/{offer_id}")
async def delete_bundle(offer_id: str, admin: AdminUser, db: DbSession):
    await bundle_service.delete(db, offer_id)
    return {"message": "Bundle deleted"}
