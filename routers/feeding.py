from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import User, Animal, FeedingRecord
from schemas import FeedingRecordCreate, FeedingRecordResponse, Point
from auth import get_current_active_user

router = APIRouter(prefix="/feeding", tags=["投喂打卡"])


def point_to_wkt(point: Point) -> str:
    return f"POINT({point.longitude} {point.latitude})"


@router.post("/", response_model=FeedingRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_feeding_record(
    record: FeedingRecordCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    animal_result = await db.execute(select(Animal).where(Animal.id == record.animal_id))
    animal = animal_result.scalar_one_or_none()
    
    if not animal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="动物不存在"
        )
    
    location_wkt = point_to_wkt(record.location)
    
    new_record = FeedingRecord(
        animal_id=record.animal_id,
        user_id=current_user.id,
        location=location_wkt,
        food_type=record.food_type,
        amount=record.amount,
        notes=record.notes
    )
    
    animal.last_seen_at = datetime.utcnow()
    animal.location = location_wkt
    
    db.add(new_record)
    await db.commit()
    await db.refresh(new_record)
    
    return new_record


@router.get("/", response_model=List[FeedingRecordResponse])
async def list_feeding_records(
    animal_id: Optional[int] = None,
    user_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    query = select(FeedingRecord)
    
    if animal_id:
        query = query.where(FeedingRecord.animal_id == animal_id)
    if user_id:
        query = query.where(FeedingRecord.user_id == user_id)
    
    query = query.offset(skip).limit(limit).order_by(FeedingRecord.created_at.desc())
    result = await db.execute(query)
    records = result.scalars().all()
    
    return records


@router.get("/animal/{animal_id}/stats")
async def get_animal_feeding_stats(
    animal_id: int,
    db: AsyncSession = Depends(get_db)
):
    animal_result = await db.execute(select(Animal).where(Animal.id == animal_id))
    animal = animal_result.scalar_one_or_none()
    
    if not animal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="动物不存在"
        )
    
    count_query = select(func.count()).where(FeedingRecord.animal_id == animal_id)
    count_result = await db.execute(count_query)
    total_feedings = count_result.scalar()
    
    latest_query = select(FeedingRecord).where(
        FeedingRecord.animal_id == animal_id
    ).order_by(FeedingRecord.created_at.desc()).limit(1)
    latest_result = await db.execute(latest_query)
    latest_feeding = latest_result.scalar_one_or_none()
    
    return {
        "animal_id": animal_id,
        "total_feedings": total_feedings,
        "last_feeding_at": latest_feeding.created_at.isoformat() if latest_feeding else None,
        "last_feeding_user": latest_feeding.user_id if latest_feeding else None
    }


@router.get("/{record_id}", response_model=FeedingRecordResponse)
async def get_feeding_record(record_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedingRecord).where(FeedingRecord.id == record_id))
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="投喂记录不存在"
        )
    
    return record
