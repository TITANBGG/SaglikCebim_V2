from datetime import datetime, timezone

from sqlalchemy import Column, String, DateTime, func, Numeric, Integer
from app.core.database import Base


class TestResult(Base):
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_id = Column(Integer, nullable=False, index=True)
    test_name = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    value = Column(Numeric(10, 2), nullable=False)
    unit = Column(String(50), nullable=True)
    ref_min = Column(Numeric(10, 2), nullable=True)
    ref_max = Column(Numeric(10, 2), nullable=True)
    status = Column(String(50), default="Normal")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False)
