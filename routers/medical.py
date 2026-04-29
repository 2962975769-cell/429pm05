import os
import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import User, Animal, MedicalRecord
from schemas import MedicalRecordCreate, MedicalRecordResponse, Point
from auth import get_current_active_user
from config import settings

router = APIRouter(prefix="/medical", tags=["医疗记录"])

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


def point_to_wkt(point: Point) -> str:
    return f"POINT({point.longitude} {point.latitude})"


@router.post("/", response_model=MedicalRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_medical_record(
    animal_id: int = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    condition: Optional[str] = Form(None),
    latitude: float = Form(...),
    longitude: float = Form(...),
    is_treated: bool = Form(False),
    treatment_notes: Optional[str] = Form(None),
    veterinary_name: Optional[str] = Form(None),
    photos: Optional[List[UploadFile]] = File(None),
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
    
    photo_urls = []
    if photos:
        for photo in photos:
            file_ext = os.path.splitext(photo.filename)[1] if photo.filename else ".jpg"
            photo_filename = f"{uuid.uuid4()}{file_ext}"
            photo_path = os.path.join(UPLOAD_DIR, photo_filename)
            
            with open(photo_path, "wb") as buffer:
                content = await photo.read()
                buffer.write(content)
            
            photo_urls.append(f"/uploads/{photo_filename}")
    
    location_wkt = point_to_wkt(Point(latitude=latitude, longitude=longitude))
    
    new_record = MedicalRecord(
        animal_id=animal_id,
        reporter_id=current_user.id,
        title=title,
        description=description,
        condition=condition,
        location=location_wkt,
        is_treated=is_treated,
        treatment_notes=treatment_notes,
        veterinary_name=veterinary_name,
        photo_urls=",".join(photo_urls) if photo_urls else None
    )
    
    db.add(new_record)
    await db.commit()
    await db.refresh(new_record)
    
    return new_record


@router.get("/", response_model=List[MedicalRecordResponse])
async def list_medical_records(
    animal_id: Optional[int] = None,
    reporter_id: Optional[int] = None,
    is_treated: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    query = select(MedicalRecord)
    
    if animal_id:
        query = query.where(MedicalRecord.animal_id == animal_id)
    if reporter_id:
        query = query.where(MedicalRecord.reporter_id == reporter_id)
    if is_treated is not None:
        query = query.where(MedicalRecord.is_treated == is_treated)
    
    query = query.offset(skip).limit(limit).order_by(MedicalRecord.created_at.desc())
    result = await db.execute(query)
    records = result.scalars().all()
    
    return records


@router.get("/stats")
async def get_medical_stats(db: AsyncSession = Depends(get_db)):
    count_query = select(func.count()).select_from(MedicalRecord)
    count_result = await db.execute(count_query)
    total_records = count_result.scalar()
    
    treated_query = select(func.count()).where(MedicalRecord.is_treated == True)
    treated_result = await db.execute(treated_query)
    total_treated = treated_result.scalar()
    
    pending_query = select(func.count()).where(MedicalRecord.is_treated == False)
    pending_result = await db.execute(pending_query)
    total_pending = pending_result.scalar()
    
    return {
        "total_medical_records": total_records,
        "total_treated": total_treated,
        "total_pending": total_pending
    }


@router.put("/{record_id}/treat", response_model=MedicalRecordResponse)
async def mark_as_treated(
    record_id: int,
    treatment_notes: Optional[str] = Form(None),
    veterinary_name: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(MedicalRecord).where(MedicalRecord.id == record_id))
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="医疗记录不存在"
        )
    
    record.is_treated = True
    if treatment_notes:
        record.treatment_notes = treatment_notes
    if veterinary_name:
        record.veterinary_name = veterinary_name
    
    await db.commit()
    await db.refresh(record)
    
    return record


@router.get("/{record_id}", response_model=MedicalRecordResponse)
async def get_medical_record(record_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(MedicalRecord).where(MedicalRecord.id == record_id))
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="医疗记录不存在"
        )
    
    return record
