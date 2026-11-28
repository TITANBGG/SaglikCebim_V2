from sqlalchemy import Column, String, DateTime, func, Integer
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class PatientAllergy(Base):
    __tablename__ = "patient_allergies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, nullable=False, index=True)
    allergen_name = Column(String(255), nullable=False)
    reaction_type = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
