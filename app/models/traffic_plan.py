from sqlalchemy import Column, Integer, String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.db import Base

class TrafficPlan(Base):
    __tablename__ = "traffic_plans"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    # "fixed" or "adaptive"
    mode = Column(String(20), nullable=False)

    # For fixed mode, link to a traffic light program (DB2)
    program_id = Column(Integer, ForeignKey("traffic_light_programs.id", ondelete="SET NULL"), nullable=True)

    # Extra options e.g. {"emergency_priority": true, "min_green": 10}
    options = Column(JSONB, nullable=False, default=dict)

    program = relationship("TrafficLightProgram", backref="traffic_plans")