from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.db import Base


class TrafficLightProgram(Base):
    __tablename__ = "traffic_light_programs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    intersection_id = Column(
        Integer,
        ForeignKey(
            "intersections.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    name = Column(
        String(100),
        nullable=False
    )

    # Safety clearance time between conflicting
    # traffic signal directions.
    #
    # Example:
    #
    # NS_GREEN
    # -> NS_YELLOW
    # -> ALL_RED
    # -> EW_GREEN
    #
    # Value is stored in seconds.
    all_red = Column(
        Integer,
        nullable=False,
        default=2
    )

    # Example:
    #
    # [
    #     {
    #         "phase_name": "North-South Green",
    #         "green_direction": "NS",
    #         "green_time": 30,
    #         "yellow_time": 3,
    #         "red_time": 35
    #     },
    #     {
    #         "phase_name": "East-West Green",
    #         "green_direction": "EW",
    #         "green_time": 25,
    #         "yellow_time": 3,
    #         "red_time": 40
    #     }
    # ]
    phases = Column(
        JSONB,
        nullable=False
    )

    intersection = relationship(
        "Intersection",
        backref="traffic_light_programs"
    )