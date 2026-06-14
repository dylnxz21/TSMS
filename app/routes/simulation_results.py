from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.models.simulation_result import SimulationResult
from app.schemas.simulation_result import SimulationResultRead

router = APIRouter(prefix="/simulation-results", tags=["Simulation Results"])

@router.get("", response_model=list[SimulationResultRead])
def list_results(db: Session = Depends(get_db)):
    return db.query(SimulationResult).order_by(SimulationResult.id.desc()).all()

@router.get("/{result_id}", response_model=SimulationResultRead)
def get_result(result_id: int, db: Session = Depends(get_db)):
    item = db.query(SimulationResult).filter(SimulationResult.id == result_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Simulation result not found")
    return item