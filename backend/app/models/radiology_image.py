from datetime import datetime, timezone

from sqlalchemy import Column, String, DateTime, func, Integer, Text, Float
from app.core.database import Base


class RadiologyImage(Base):
    __tablename__ = "radiology_images"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    modality = Column(String(50), nullable=False)
    body_part = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False, default="uploaded")
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False)


class RadiologyFinding(Base):
    __tablename__ = "radiology_findings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    image_id = Column(Integer, nullable=False, index=True)
    finding_type = Column(String(100), nullable=False)
    tr_name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    confidence = Column(Float, nullable=False)
    severity = Column(String(50), nullable=True)
    location = Column(String(100), nullable=True)
    suggested_actions = Column(Text, nullable=True)
    heatmap_path = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False)
