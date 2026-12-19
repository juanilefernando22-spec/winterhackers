from __future__ import annotations

import secrets
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_organiser
from ..database import get_db
from ..models import GiftPreference, WeddingEvent
from ..schemas import GiftUpdateRequest

router = APIRouter(prefix="/api/gifts", tags=["Gift Ideas"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.get("")
def list_gifts(auth=Depends(get_current_organiser), db: Session = Depends(get_db)):
    _org, wedding = auth
    items = (
        db.query(GiftPreference)
        .filter(GiftPreference.wedding_id == wedding.id)
        .order_by(GiftPreference.id.desc())
        .all()
    )
    return {
        "gift_intro_note": wedding.gift_intro_note,
        "items": [
            {
                "id": g.id,
                "name": g.name,
                "category": g.category,
                "description": g.description,
                "estimated_price": g.estimated_price,
                "external_link": g.external_link,
                "image_url": g.image_url,
                "created_at": g.created_at.isoformat(),
            }
            for g in items
        ],
    }


@router.get("/public/{organiser_code}")
def public_gifts_view(organiser_code: str, db: Session = Depends(get_db)):
    wedding = db.query(WeddingEvent).filter(WeddingEvent.organiser_code == organiser_code.strip().upper()).first()
    if not wedding:
        raise HTTPException(status_code=404, detail="Wedding not found")
    items = (
        db.query(GiftPreference)
        .filter(GiftPreference.wedding_id == wedding.id)
        .order_by(GiftPreference.id.desc())
        .all()
    )
    return {
        "couple_names": wedding.couple_names,
        "gift_intro_note": wedding.gift_intro_note,
        "items": [
            {
                "id": g.id,
                "name": g.name,
                "category": g.category,
                "description": g.description,
                "estimated_price": g.estimated_price,
                "external_link": g.external_link,
                "image_url": g.image_url,
            }
            for g in items
        ],
    }


@router.post("")
async def create_gift(
    name: str = Form(...),
    category: str = Form("Home & Living"),
    description: str = Form(""),
    estimated_price: str = Form(""),
    external_link: str = Form(""),
    image_url: str = Form(""),
    image: Optional[UploadFile] = File(None),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    saved_url = image_url.strip()

    if image and image.filename:
        ext = Path(image.filename).suffix.lower() or ".jpg"
        if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            raise HTTPException(status_code=400, detail="Unsupported image format.")
        filename = f"gift_{wedding.id}_{secrets.token_hex(6)}{ext}"
        target = UPLOAD_DIR / filename
        content = await image.read()
        target.write_bytes(content)
        saved_url = f"/uploads/{filename}"

    gift = GiftPreference(
        wedding_id=wedding.id,
        name=name.strip(),
        category=category.strip() or "Home & Living",
        description=description.strip(),
        estimated_price=estimated_price.strip(),
        external_link=external_link.strip(),
        image_url=saved_url,
    )
    db.add(gift)
    db.commit()
    db.refresh(gift)
    return {
        "id": gift.id,
        "name": gift.name,
        "category": gift.category,
        "description": gift.description,
        "estimated_price": gift.estimated_price,
        "external_link": gift.external_link,
        "image_url": gift.image_url,
        "created_at": gift.created_at.isoformat(),
    }


@router.put("/{gift_id}")
def update_gift(
    gift_id: int,
    payload: GiftUpdateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    gift = db.query(GiftPreference).filter(GiftPreference.id == gift_id, GiftPreference.wedding_id == wedding.id).first()
    if not gift:
        raise HTTPException(status_code=404, detail="Gift suggestion not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(gift, k, v)
    db.commit()
    db.refresh(gift)
    return {
        "id": gift.id,
        "name": gift.name,
        "category": gift.category,
        "description": gift.description,
        "estimated_price": gift.estimated_price,
        "external_link": gift.external_link,
        "image_url": gift.image_url,
    }


@router.delete("/{gift_id}")
def delete_gift(
    gift_id: int,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    gift = db.query(GiftPreference).filter(GiftPreference.id == gift_id, GiftPreference.wedding_id == wedding.id).first()
    if not gift:
        raise HTTPException(status_code=404, detail="Gift suggestion not found")
    db.delete(gift)
    db.commit()
    return {"status": "deleted"}
