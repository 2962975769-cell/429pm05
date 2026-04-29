import os
import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from geoalchemy2.functions import ST_Distance, ST_GeomFromText
from database import get_db
from models import User, Animal
from schemas import (
    AnimalCreate, AnimalResponse, AnimalListResponse, 
    MapFeatureCollection, MapPoint, Point
)
from auth import get_current_active_user
from config import settings

router = APIRouter(prefix="/animals", tags=["动物档案"])

UPLOAD_DIR = settings.UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


def generate_unique_id() -> str:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    short_uuid = str(uuid.uuid4())[:4].upper()
    return f"AN-{timestamp}-{short_uuid}"


def point_to_wkt(point: Point) -> str:
    return f"POINT({point.longitude} {point.latitude})"


@router.post("/", response_model=AnimalResponse, status_code=status.HTTP_201_CREATED)
async def create_animal(
    name: Optional[str] = Form(None),
    animal_type: str = Form("other"),
    gender: str = Form("unknown"),
    age_estimate: Optional[str] = Form(None),
    color: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    latitude: float = Form(...),
    longitude: float = Form(...),
    is_neutered: bool = Form(False),
    is_vaccinated: bool = Form(False),
    photo: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    photo_url = None
    if photo:
        file_ext = os.path.splitext(photo.filename)[1] if photo.filename else ".jpg"
        photo_filename = f"{uuid.uuid4()}{file_ext}"
        photo_path = os.path.join(UPLOAD_DIR, photo_filename)
        
        with open(photo_path, "wb") as buffer:
            content = await photo.read()
            buffer.write(content)
        
        photo_url = f"/uploads/{photo_filename}"
    
    unique_id = generate_unique_id()
    location_wkt = point_to_wkt(Point(latitude=latitude, longitude=longitude))
    
    new_animal = Animal(
        unique_id=unique_id,
        name=name,
        animal_type=animal_type,
        gender=gender,
        age_estimate=age_estimate,
        color=color,
        description=description,
        photo_url=photo_url,
        location=location_wkt,
        is_neutered=is_neutered,
        is_vaccinated=is_vaccinated,
        creator_id=current_user.id
    )
    
    db.add(new_animal)
    await db.commit()
    await db.refresh(new_animal)
    
    return new_animal


@router.get("/", response_model=AnimalListResponse)
async def list_animals(
    skip: int = 0,
    limit: int = 100,
    animal_type: Optional[str] = None,
    tnr_status: Optional[str] = None,
    is_neutered: Optional[bool] = None,
    db: AsyncSession = Depends(get_db)
):
    query = select(Animal)
    
    if animal_type:
        query = query.where(Animal.animal_type == animal_type)
    if tnr_status:
        query = query.where(Animal.tnr_status == tnr_status)
    if is_neutered is not None:
        query = query.where(Animal.is_neutered == is_neutered)
    
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    query = query.offset(skip).limit(limit).order_by(Animal.created_at.desc())
    result = await db.execute(query)
    animals = result.scalars().all()
    
    return AnimalListResponse(total=total, items=animals)


@router.get("/map", response_model=MapFeatureCollection)
async def get_animals_for_map(
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius: float = 5000,
    db: AsyncSession = Depends(get_db)
):
    query = select(Animal)
    
    if latitude is not None and longitude is not None:
        center_wkt = point_to_wkt(Point(latitude=latitude, longitude=longitude))
        query = query.where(
            ST_Distance(
                Animal.location,
                ST_GeomFromText(center_wkt, 4326)
            ) <= radius
        )
    
    result = await db.execute(query)
    animals = result.scalars().all()
    
    features = []
    for animal in animals:
        coords = animal.location
        lon, lat = coords.x, coords.y
        
        properties = {
            "id": animal.id,
            "unique_id": animal.unique_id,
            "name": animal.name,
            "type": animal.animal_type.value if hasattr(animal.animal_type, 'value') else animal.animal_type,
            "gender": animal.gender.value if hasattr(animal.gender, 'value') else animal.gender,
            "tnr_status": animal.tnr_status.value if hasattr(animal.tnr_status, 'value') else animal.tnr_status,
            "is_neutered": animal.is_neutered,
            "is_vaccinated": animal.is_vaccinated,
            "photo_url": animal.photo_url,
            "last_seen_at": animal.last_seen_at.isoformat() if animal.last_seen_at else None
        }
        
        features.append(MapPoint(
            geometry={
                "type": "Point",
                "coordinates": [lon, lat]
            },
            properties=properties
        ))
    
    return MapFeatureCollection(features=features)


@router.get("/{animal_id}", response_model=AnimalResponse)
async def get_animal(animal_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Animal).where(Animal.id == animal_id))
    animal = result.scalar_one_or_none()
    
    if not animal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="动物不存在"
        )
    
    return animal


@router.put("/{animal_id}", response_model=AnimalResponse)
async def update_animal(
    animal_id: int,
    name: Optional[str] = Form(None),
    animal_type: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    age_estimate: Optional[str] = Form(None),
    color: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    is_neutered: Optional[bool] = Form(None),
    is_vaccinated: Optional[bool] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(Animal).where(Animal.id == animal_id))
    animal = result.scalar_one_or_none()
    
    if not animal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="动物不存在"
        )
    
    update_data = {}
    
    if name is not None:
        update_data["name"] = name
    if animal_type is not None:
        update_data["animal_type"] = animal_type
    if gender is not None:
        update_data["gender"] = gender
    if age_estimate is not None:
        update_data["age_estimate"] = age_estimate
    if color is not None:
        update_data["color"] = color
    if description is not None:
        update_data["description"] = description
    if latitude is not None and longitude is not None:
        update_data["location"] = point_to_wkt(Point(latitude=latitude, longitude=longitude))
        update_data["last_seen_at"] = datetime.utcnow()
    if is_neutered is not None:
        update_data["is_neutered"] = is_neutered
    if is_vaccinated is not None:
        update_data["is_vaccinated"] = is_vaccinated
    
    if photo:
        file_ext = os.path.splitext(photo.filename)[1] if photo.filename else ".jpg"
        photo_filename = f"{uuid.uuid4()}{file_ext}"
        photo_path = os.path.join(UPLOAD_DIR, photo_filename)
        
        with open(photo_path, "wb") as buffer:
            content = await photo.read()
            buffer.write(content)
        
        update_data["photo_url"] = f"/uploads/{photo_filename}"
    
    for key, value in update_data.items():
        setattr(animal, key, value)
    
    await db.commit()
    await db.refresh(animal)
    
    return animal
