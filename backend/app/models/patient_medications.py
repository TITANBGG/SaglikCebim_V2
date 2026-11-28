from sqlalchemy import Column, DateTime, Integer, String, func
from app.core.database import Base


class PatientMedication(Base):
    __tablename__ = "patient_medications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    medication_name = Column(String(255), nullable=False)
    dosage = Column(String(255), nullable=True)
    start_date = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
