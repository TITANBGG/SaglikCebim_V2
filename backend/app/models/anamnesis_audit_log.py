from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class AnamnesisAuditLog(Base):
    __tablename__ = "anamnesis_audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    action = Column(String(255), nullable=False)
    changes_json = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
