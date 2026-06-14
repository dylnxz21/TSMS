from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from app.db import Base

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    scenario_id = Column(Integer, ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False)

    # "school", "concert", "sports", "emergency"
    type = Column(String(50), nullable=False)

    # seconds from scenario start (same timeline as simulation)
    start_time = Column(Integer, nullable=False)
    end_time = Column(Integer, nullable=False)

    # which direction gets the burst: "NS" or "EW"
    direction = Column(String(2), nullable=False)

    # intensity factor (multiplies the baseline)
    intensity = Column(Integer, nullable=False, default=2)

    # extra metadata if you want
    meta = Column(JSONB, nullable=False, default=dict)