from sqlalchemy import Column, Integer, String, Text
from app.db import Base

class Intersection(Base):
    __tablename__ = "intersections"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(200), nullable=True)
    number_of_lanes = Column(Integer, nullable=False)
    description = Column(Text, nullable=True)