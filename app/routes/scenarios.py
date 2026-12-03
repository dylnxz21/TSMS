from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.scenario import Scenario
from app.schemas.scenario import ScenarioCreate, ScenarioRead
from app.services.deps import get_db
from app.services.auth_dependencies import (
    get_current_user,
    require_administrator
)

router = APIRouter(
    prefix="/scenarios",
    tags=["Scenarios"]
)


@router.post(
    "",
    response_model=ScenarioRead,
    dependencies=[Depends(require_administrator)]
)
def create_scenario(
    payload: ScenarioCreate,
    db: Session = Depends(get_db)
):
    item = Scenario(
        name=payload.name,
        description=payload.description,
        start_time=payload.start_time,
        duration=payload.duration,
        baseline_inflow=payload.baseline_inflow,
       
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return ScenarioRead(
        id=item.id,
        name=item.name,
        description=item.description,
        start_time=item.start_time,
        duration=item.duration,
        baseline_inflow=item.baseline_inflow,
        
    )


@router.get(
    "",
    response_model=list[ScenarioRead],
    dependencies=[Depends(get_current_user)]
)
def list_scenarios(
    db: Session = Depends(get_db)
):
    items = (
        db.query(Scenario)
        .order_by(Scenario.id.desc())
        .all()
    )

    return [
        ScenarioRead(
            id=i.id,
            name=i.name,
            description=i.description,
            start_time=i.start_time,
            duration=i.duration,
            baseline_inflow=i.baseline_inflow,
            
        )
        for i in items
    ]


@router.get(
    "/{scenario_id}",
    response_model=ScenarioRead,
    dependencies=[Depends(get_current_user)]
)
def get_scenario(
    scenario_id: int,
    db: Session = Depends(get_db)
):
    i = (
        db.query(Scenario)
        .filter(Scenario.id == scenario_id)
        .first()
    )

    if not i:
        raise HTTPException(
            status_code=404,
            detail="Scenario not found"
        )

    return ScenarioRead(
        id=i.id,
        name=i.name,
        description=i.description,
        start_time=i.start_time,
        duration=i.duration,
        baseline_inflow=i.baseline_inflow,
        
    )


@router.delete(
    "/{scenario_id}",
    dependencies=[Depends(require_administrator)]
)
def delete_scenario(
    scenario_id: int,
    db: Session = Depends(get_db)
):
    i = (
        db.query(Scenario)
        .filter(Scenario.id == scenario_id)
        .first()
    )

    if not i:
        raise HTTPException(
            status_code=404,
            detail="Scenario not found"
        )

    db.delete(i)
    db.commit()

    return {
        "deleted": True,
        "id": scenario_id
    }