from sqlalchemy import Column, String, DateTime, func, Integer
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class PatientCondition(Base):
    __tablename__ = "patient_conditions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, nullable=False, index=True)
    condition_name = Column(String(255), nullable=False)
    diagnosis_date = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
