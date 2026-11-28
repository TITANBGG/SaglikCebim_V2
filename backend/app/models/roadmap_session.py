import uuid
from sqlalchemy import Column, String, Boolean, Text, DateTime, Integer, ForeignKey, func
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from app.core.database import Base


class RoadmapSession(Base):
    """Üretilen ClinicalRoadmap'lerin kalıcı kaydı."""
    __tablename__ = "roadmap_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_level = Column(String(20), nullable=True)
    chief_complaint = Column(Text, nullable=True)
    roadmap_json = Column(SQLiteJSON, nullable=True)
    safety_validated = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
