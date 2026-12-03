from sqlalchemy import Column, Integer, String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.db import Base


class TrafficPlan(Base):
    __tablename__ = "traffic_plans"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    name = Column(
        String(100),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    # --------------------------------------------------
    # INTERSECTION
    # --------------------------------------------------
    # Every traffic plan belongs to one intersection.
    # This applies to both fixed and adaptive plans.

    intersection_id = Column(
        Integer,
        ForeignKey(
            "intersections.id",
            ondelete="CASCADE"
        ),
        nullable=True
    )

    # --------------------------------------------------
    # PLAN MODE
    # --------------------------------------------------
    # "fixed" or "adaptive"

    mode = Column(
        String(20),
        nullable=False
    )

    # --------------------------------------------------
    # TRAFFIC SIGNAL PROGRAM
    # --------------------------------------------------
    # Used only for fixed plans.
    #
    # Adaptive plans do not need a traffic signal
    # program because their timings are calculated
    # dynamically.

    program_id = Column(
        Integer,
        ForeignKey(
            "traffic_light_programs.id",
            ondelete="SET NULL"
        ),
        nullable=True
    )

    # --------------------------------------------------
    # ADAPTIVE OPTIONS
    # --------------------------------------------------
    # Example:
    #
    # {
    #     "min_green": 10,
    #     "max_green": 30,
    #     "review_interval": 5,
    #     "all_red": 2,
    #     "service_time": 2
    # }

    options = Column(
        JSONB,
        nullable=False,
        default=dict
    )

    # --------------------------------------------------
    # RELATIONSHIPS
    # --------------------------------------------------

    intersection = relationship(
        "Intersection",
        backref="traffic_plans"
    )

    program = relationship(
        "TrafficLightProgram",
        backref="traffic_plans"
    )