from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class PatientSymptomSnapshot(Base):
    __tablename__ = "patient_symptom_snapshots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    symptoms_json = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
