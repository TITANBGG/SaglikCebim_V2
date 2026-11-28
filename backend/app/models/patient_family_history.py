from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class PatientFamilyHistory(Base):
    __tablename__ = "patient_family_histories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    relation_type = Column(String(255), nullable=False)
    condition_name = Column(String(255), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
