from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.intersection import Intersection
from app.models.traffic_light_program import TrafficLightProgram
from app.schemas.traffic_light_program import (
    TrafficLightProgramCreate,
    TrafficLightProgramRead
)
from app.services.deps import get_db
from app.services.auth_dependencies import (
    get_current_user,
    require_administrator
)

router = APIRouter(
    prefix="/traffic-light-programs",
    tags=["Traffic Light Programs"]
)


@router.post(
    "",
    response_model=TrafficLightProgramRead,
    dependencies=[Depends(require_administrator)]
)
def create_program(
    payload: TrafficLightProgramCreate,
    db: Session = Depends(get_db)
):
    # Validate that the intersection exists
    intersection = (
        db.query(Intersection)
        .filter(Intersection.id == payload.intersection_id)
        .first()
    )

    if not intersection:
        raise HTTPException(
            status_code=404,
            detail="Intersection not found"
        )

    item = TrafficLightProgram(**payload.model_dump())

    db.add(item)
    db.commit()
    db.refresh(item)

    return item


@router.get(
    "",
    response_model=list[TrafficLightProgramRead],
    dependencies=[Depends(get_current_user)]
)
def list_programs(
    db: Session = Depends(get_db)
):
    return (
        db.query(TrafficLightProgram)
        .order_by(TrafficLightProgram.id.desc())
        .all()
    )


@router.get(
    "/by-intersection/{intersection_id}",
    response_model=list[TrafficLightProgramRead],
    dependencies=[Depends(get_current_user)]
)
def programs_for_intersection(
    intersection_id: int,
    db: Session = Depends(get_db)
):
    return (
        db.query(TrafficLightProgram)
        .filter(
            TrafficLightProgram.intersection_id == intersection_id
        )
        .order_by(TrafficLightProgram.id.desc())
        .all()
    )


@router.get(
    "/{program_id}",
    response_model=TrafficLightProgramRead,
    dependencies=[Depends(get_current_user)]
)
def get_program(
    program_id: int,
    db: Session = Depends(get_db)
):
    item = (
        db.query(TrafficLightProgram)
        .filter(TrafficLightProgram.id == program_id)
        .first()
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Traffic light program not found"
        )

    return item


@router.delete(
    "/{program_id}",
    dependencies=[Depends(require_administrator)]
)
def delete_program(
    program_id: int,
    db: Session = Depends(get_db)
):
    item = (
        db.query(TrafficLightProgram)
        .filter(TrafficLightProgram.id == program_id)
        .first()
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Traffic light program not found"
        )

    db.delete(item)
    db.commit()

    return {
        "deleted": True,
        "id": program_id
    }