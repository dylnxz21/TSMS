from sqlalchemy import Column, Integer, String, Boolean, Float, ForeignKey
from app.db import Base

class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(Integer, ForeignKey("road_connections.id"), nullable=False)

    incident_type = Column(String, nullable=False)  # accident, closure, construction
    severity = Column(Integer, nullable=False, default=1)  # 1 low, 2 medium, 3 high
    description = Column(String, nullable=True)
    active = Column(Boolean, default=True)

    delay_impact = Column(Float, default=0.0)
    queue_impact = Column(Float, default=0.0)