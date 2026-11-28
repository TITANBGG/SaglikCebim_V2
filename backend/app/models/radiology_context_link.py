from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class RadiologyContextLink(Base):
    __tablename__ = "radiology_context_links"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    image_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    context_text = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
