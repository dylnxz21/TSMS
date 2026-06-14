from sqlalchemy import Column, Integer, Float, ForeignKey
from app.db import Base

class RoadConnection(Base):
    __tablename__ = "road_connections"

    id = Column(Integer, primary_key=True, index=True)
    from_intersection_id = Column(Integer, ForeignKey("intersections.id"), nullable=False)
    to_intersection_id = Column(Integer, ForeignKey("intersections.id"), nullable=False)

    travel_time = Column(Float, nullable=False, default=60.0)
    distance = Column(Float, nullable=False, default=1.0)
    queue_length = Column(Float, nullable=False, default=0.0)
    average_delay = Column(Float, nullable=False, default=0.0)