from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base


class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    name = Column(
        String(120),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    # Simulation start time in seconds
    start_time = Column(
        Integer,
        nullable=False,
        default=0
    )

    # Simulation duration in seconds
    duration = Column(
        Integer,
        nullable=False
    )

    # Example:
    # {
    #     "north": 0.2,
    #     "south": 0.2,
    #     "east": 0.1,
    #     "west": 0.1
    # }
    baseline_inflow = Column(
        JSONB,
        nullable=False,
        default=dict
    )
    # Kept only for compatibility with the existing database.
    # The frontend and simulation no longer use this field.
    events_enabled = Column(
        Integer,
        nullable=False,
        default=0
    )