from sqlalchemy import Column, String, DateTime, Boolean, func
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.core.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    body = Column(String, nullable=False)
    notification_type = Column(String(50), default="reminder")  # reminder, alert, weekly_summary, article
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
