from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.db import Base

class TrafficLightProgram(Base):
    __tablename__ = "traffic_light_programs"

    id = Column(Integer, primary_key=True, index=True)
    intersection_id = Column(Integer, ForeignKey("intersections.id", ondelete="CASCADE"), nullable=False)

    name = Column(String(100), nullable=False)

    # Example: [{"phase":"NS_GREEN", "duration":30}, {"phase":"EW_GREEN", "duration":25}]
    phases = Column(JSONB, nullable=False)

    intersection = relationship("Intersection", backref="traffic_light_programs")