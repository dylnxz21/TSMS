from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.models.event import Event
from app.models.scenario import Scenario
from app.schemas.event import EventCreate, EventRead

router = APIRouter(prefix="/events", tags=["Events"])

@router.post("", response_model=EventRead)
def create_event(payload: EventCreate, db: Session = Depends(get_db)):
    scenario = db.query(Scenario).filter(Scenario.id == payload.scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be > start_time")

    direction = payload.direction.upper().strip()
    if direction not in ["NS", "EW"]:
        raise HTTPException(status_code=400, detail="direction must be NS or EW")

    item = Event(
        scenario_id=payload.scenario_id,
        type=payload.type.lower().strip(),
        start_time=payload.start_time,
        end_time=payload.end_time,
        direction=direction,
        intensity=payload.intensity,
        meta=payload.meta,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

@router.get("/by-scenario/{scenario_id}", response_model=list[EventRead])
def list_events_for_scenario(scenario_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Event)
        .filter(Event.scenario_id == scenario_id)
        .order_by(Event.start_time.asc())
        .all()
    )

@router.delete("/{event_id}")
def delete_event(event_id: int, db: Session = Depends(get_db)):
    item = db.query(Event).filter(Event.id == event_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Event not found")
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": event_id}