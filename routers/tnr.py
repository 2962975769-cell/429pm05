import os
import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import User, Animal, TNRRecord
from schemas import TNRRecordCreate, TNRRecordResponse, Point
from auth import get_current_active_user
from config import settings

router = APIRouter(prefix="/tnr", tags=["TNR状态追踪"])

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


def point_to_wkt(point: Point) -> str:
    return f"POINT({point.longitude} {point.latitude})"


@router.post("/", response_model=TNRRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_tnr_record(
    animal_id: int = Form(...),
    status: str = Form(...),
    notes: Optional[str] = Form(None),
    latitude: float = Form(...),
    longitude: float = Form(...),
    trapped_at: Optional[datetime] = Form(None),
    neutered_at: Optional[datetime] = Form(None),
    released_at: Optional[datetime] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    animal_result = await db.execute(select(Animal).where(Animal.id == animal_id))
    animal = animal_result.scalar_one_or_none()
    
    if not animal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="动物不存在"
        )
    
    photo_url = None
    if photo:
        file_ext = os.path.splitext(photo.filename)[1] if photo.filename else ".jpg"
        photo_filename = f"{uuid.uuid4()}{file_ext}"
        photo_path = os.path.join(UPLOAD_DIR, photo_filename)
        
        with open(photo_path, "wb") as buffer:
            content = await photo.read()
            buffer.write(content)
        
        photo_url = f"/uploads/{photo_filename}"
    
    location_wkt = point_to_wkt(Point(latitude=latitude, longitude=longitude))
    
    new_record = TNRRecord(
        animal_id=animal_id,
        user_id=current_user.id,
        status=status,
        location=location_wkt,
        notes=notes,
        photo_url=photo_url,
        trapped_at=trapped_at,
        neutered_at=neutered_at,
        released_at=released_at
    )
    
    animal.tnr_status = status
    if status == "neutered" or status == "released":
        animal.is_neutered = True
    
    db.add(new_record)
    await db.commit()
    await db.refresh(new_record)
    
    return new_record


@router.get("/", response_model=List[TNRRecordResponse])
async def list_tnr_records(
    animal_id: Optional[int] = None,
    user_id: Optional[int] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    query = select(TNRRecord)
    
    if animal_id:
        query = query.where(TNRRecord.animal_id == animal_id)
    if user_id:
        query = query.where(TNRRecord.user_id == user_id)
    if status:
        query = query.where(TNRRecord.status == status)
    
    query = query.offset(skip).limit(limit).order_by(TNRRecord.created_at.desc())
    result = await db.execute(query)
    records = result.scalars().all()
    
    return records


@router.get("/stats")
async def get_tnr_stats(db: AsyncSession = Depends(get_db)):
    count_query = select(func.count()).select_from(TNRRecord)
    count_result = await db.execute(count_query)
    total_records = count_result.scalar()
    
    status_query = select(
        TNRRecord.status,
        func.count(TNRRecord.id).label('count')
    ).group_by(TNRRecord.status)
    status_result = await db.execute(status_query)
    status_stats = status_result.all()
    
    neutered_query = select(func.count()).where(Animal.is_neutered == True)
    neutered_result = await db.execute(neutered_query)
    total_neutered = neutered_result.scalar()
    
    return {
        "total_tnr_records": total_records,
        "total_neutered_animals": total_neutered,
        "status_breakdown": [
            {"status": str(row.status), "count": row.count}
            for row in status_stats
        ]
    }


@router.get("/{record_id}", response_model=TNRRecordResponse)
async def get_tnr_record(record_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(TNRRecord).where(TNRRecord.id == record_id))
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="TNR记录不存在"
        )
    
    return record
