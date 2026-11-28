from sqlalchemy import Column, Integer, Float, String, DateTime, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class SusSurvey(Base):
    __tablename__ = "sus_surveys"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, nullable=True)   # Anonim de olabilir
    scores     = Column(JSON, nullable=False)      # {"q1": 4, "q2": 2, ...}
    sus_score  = Column(Float, nullable=False)     # Hesaplanmış SUS skoru (0-100)
    role       = Column(String(50), nullable=True) # "hasta", "hekim", "öğrenci"
    comment    = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
