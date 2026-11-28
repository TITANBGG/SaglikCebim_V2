from sqlalchemy import Column, String, DateTime, func, Integer
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, nullable=False, index=True, unique=True)
    age = Column(String(10), nullable=True)
    gender = Column(String(10), nullable=True)  # Male, Female, Other
    height = Column(String(10), nullable=True)
    weight = Column(String(10), nullable=True)
    blood_type = Column(String(10), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
