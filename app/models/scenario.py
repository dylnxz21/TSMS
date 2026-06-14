from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from app.db import Base

class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)

    # simulation time range
    start_time = Column(Integer, nullable=False, default=0)   # seconds
    duration = Column(Integer, nullable=False)               # seconds

    # Example baseline inflow:
    # {"north": 0.2, "south": 0.2, "east": 0.1, "west": 0.1}
    # values represent vehicles per second (or per minute - you decide, but be consistent)
    baseline_inflow = Column(JSONB, nullable=False, default=dict)

    events_enabled = Column(Integer, nullable=False, default=0)  # 0/1 (simple for now)