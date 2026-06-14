from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.schemas.traffic_plan import TrafficPlanCreate, TrafficPlanRead
from app.services.deps import get_db

router = APIRouter(prefix="/traffic-plans", tags=["Traffic Plans"])

@router.post("", response_model=TrafficPlanRead)
def create_plan(payload: TrafficPlanCreate, db: Session = Depends(get_db)):
    mode = payload.mode.lower().strip()

    if mode not in ["fixed", "adaptive"]:
        raise HTTPException(status_code=400, detail="mode must be 'fixed' or 'adaptive'")

    # Validation rule:
    # - fixed => program_id must exist
    # - adaptive => program_id must be None (optional but recommended)
    if mode == "fixed":
        if payload.program_id is None:
            raise HTTPException(status_code=400, detail="program_id is required when mode='fixed'")
        program = db.query(TrafficLightProgram).filter(TrafficLightProgram.id == payload.program_id).first()
        if not program:
            raise HTTPException(status_code=404, detail="Traffic light program not found")
    else:
        # adaptive
        # allow program_id to be null
        pass

    item = TrafficPlan(
        name=payload.name,
        description=payload.description,
        mode=mode,
        program_id=payload.program_id if mode == "fixed" else None,
        options=payload.options,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

@router.get("", response_model=list[TrafficPlanRead])
def list_plans(db: Session = Depends(get_db)):
    return db.query(TrafficPlan).order_by(TrafficPlan.id.desc()).all()

@router.get("/{plan_id}", response_model=TrafficPlanRead)
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    item = db.query(TrafficPlan).filter(TrafficPlan.id == plan_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Traffic plan not found")
    return item

@router.delete("/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db)):
    item = db.query(TrafficPlan).filter(TrafficPlan.id == plan_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Traffic plan not found")
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": plan_id}