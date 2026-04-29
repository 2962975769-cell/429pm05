from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from models import AnimalType, Gender, TNRStatus


class UserBase(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: str = Field(..., max_length=100)
    phone: Optional[str] = Field(None, max_length=20)


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserResponse(UserBase):
    id: int
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenData(BaseModel):
    user_id: Optional[int] = None


class Point(BaseModel):
    latitude: float
    longitude: float


class AnimalBase(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    animal_type: AnimalType = Field(default=AnimalType.OTHER)
    gender: Gender = Field(default=Gender.UNKNOWN)
    age_estimate: Optional[str] = Field(None, max_length=50)
    color: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    location: Point
    is_neutered: bool = False
    is_vaccinated: bool = False


class AnimalCreate(AnimalBase):
    pass


class AnimalResponse(AnimalBase):
    id: int
    unique_id: str
    photo_url: Optional[str] = None
    last_seen_at: datetime
    tnr_status: TNRStatus
    creator_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AnimalListResponse(BaseModel):
    total: int
    items: List[AnimalResponse]


class FeedingRecordBase(BaseModel):
    food_type: Optional[str] = Field(None, max_length=100)
    amount: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    location: Point


class FeedingRecordCreate(FeedingRecordBase):
    animal_id: int


class FeedingRecordResponse(FeedingRecordBase):
    id: int
    animal_id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TNRRecordBase(BaseModel):
    status: TNRStatus
    notes: Optional[str] = None
    location: Point
    trapped_at: Optional[datetime] = None
    neutered_at: Optional[datetime] = None
    released_at: Optional[datetime] = None


class TNRRecordCreate(TNRRecordBase):
    animal_id: int


class TNRRecordResponse(TNRRecordBase):
    id: int
    animal_id: int
    user_id: int
    photo_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MedicalRecordBase(BaseModel):
    title: str = Field(..., max_length=200)
    description: Optional[str] = None
    condition: Optional[str] = Field(None, max_length=100)
    location: Point
    is_treated: bool = False
    treatment_notes: Optional[str] = None
    veterinary_name: Optional[str] = Field(None, max_length=200)


class MedicalRecordCreate(MedicalRecordBase):
    animal_id: int


class MedicalRecordResponse(MedicalRecordBase):
    id: int
    animal_id: int
    reporter_id: int
    photo_urls: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MapPoint(BaseModel):
    type: str = "Feature"
    geometry: dict
    properties: dict


class MapFeatureCollection(BaseModel):
    type: str = "FeatureCollection"
    features: List[MapPoint]
