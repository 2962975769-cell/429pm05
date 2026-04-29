from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean, Float, Enum as SQLEnum
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
import enum
from database import Base


class AnimalType(str, enum.Enum):
    CAT = "cat"
    DOG = "dog"
    OTHER = "other"


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


class TNRStatus(str, enum.Enum):
    NOT_TREATED = "not_treated"
    TRAAPPED = "trapped"
    NEUTERED = "neutered"
    RELEASED = "released"
    DECEASED = "deceased"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    phone = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    animals = relationship("Animal", back_populates="creator")
    feedings = relationship("FeedingRecord", back_populates="user")
    tnr_records = relationship("TNRRecord", back_populates="user")
    medical_records = relationship("MedicalRecord", back_populates="reporter")


class Animal(Base):
    __tablename__ = "animals"

    id = Column(Integer, primary_key=True, index=True)
    unique_id = Column(String(20), unique=True, index=True, nullable=False)
    name = Column(String(100))
    animal_type = Column(SQLEnum(AnimalType), default=AnimalType.OTHER)
    gender = Column(SQLEnum(Gender), default=Gender.UNKNOWN)
    age_estimate = Column(String(50))
    color = Column(String(100))
    description = Column(Text)
    photo_url = Column(String(500))
    
    location = Column(Geometry('POINT', srid=4326))
    last_seen_at = Column(DateTime, default=datetime.utcnow)
    
    tnr_status = Column(SQLEnum(TNRStatus), default=TNRStatus.NOT_TREATED)
    is_neutered = Column(Boolean, default=False)
    is_vaccinated = Column(Boolean, default=False)
    
    creator_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator = relationship("User", back_populates="animals")
    feedings = relationship("FeedingRecord", back_populates="animal")
    tnr_records = relationship("TNRRecord", back_populates="animal")
    medical_records = relationship("MedicalRecord", back_populates="animal")


class FeedingRecord(Base):
    __tablename__ = "feeding_records"

    id = Column(Integer, primary_key=True, index=True)
    animal_id = Column(Integer, ForeignKey("animals.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    location = Column(Geometry('POINT', srid=4326))
    food_type = Column(String(100))
    amount = Column(String(50))
    notes = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    animal = relationship("Animal", back_populates="feedings")
    user = relationship("User", back_populates="feedings")


class TNRRecord(Base):
    __tablename__ = "tnr_records"

    id = Column(Integer, primary_key=True, index=True)
    animal_id = Column(Integer, ForeignKey("animals.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    status = Column(SQLEnum(TNRStatus), nullable=False)
    location = Column(Geometry('POINT', srid=4326))
    notes = Column(Text)
    photo_url = Column(String(500))
    
    trapped_at = Column(DateTime)
    neutered_at = Column(DateTime)
    released_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    animal = relationship("Animal", back_populates="tnr_records")
    user = relationship("User", back_populates="tnr_records")


class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id = Column(Integer, primary_key=True, index=True)
    animal_id = Column(Integer, ForeignKey("animals.id"), nullable=False)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    title = Column(String(200), nullable=False)
    description = Column(Text)
    condition = Column(String(100))
    location = Column(Geometry('POINT', srid=4326))
    photo_urls = Column(Text)
    
    is_treated = Column(Boolean, default=False)
    treatment_notes = Column(Text)
    veterinary_name = Column(String(200))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    animal = relationship("Animal", back_populates="medical_records")
    reporter = relationship("User", back_populates="medical_records")
