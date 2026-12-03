from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.models.intersection import Intersection

from app.schemas.traffic_plan import (
    TrafficPlanCreate,
    TrafficPlanRead
)

from app.services.deps import get_db

from app.services.auth_dependencies import (
    get_current_user,
    require_administrator
)


router = APIRouter(
    prefix="/traffic-plans",
    tags=["Traffic Plans"]
)


# ======================================================
# CREATE TRAFFIC PLAN
# ======================================================

@router.post(
    "",
    response_model=TrafficPlanRead,
    dependencies=[Depends(require_administrator)]
)
def create_plan(
    payload: TrafficPlanCreate,
    db: Session = Depends(get_db)
):

    mode = payload.mode.lower().strip()


    # ==================================================
    # VALIDATE MODE
    # ==================================================

    if mode not in [
        "fixed",
        "adaptive"
    ]:

        raise HTTPException(
            status_code=400,
            detail=(
                "mode must be "
                "'fixed' or 'adaptive'"
            )
        )


    # ==================================================
    # VALIDATE INTERSECTION
    # ==================================================

    intersection = (
        db.query(Intersection)
        .filter(
            Intersection.id
            == payload.intersection_id
        )
        .first()
    )


    if not intersection:

        raise HTTPException(
            status_code=404,
            detail="Intersection not found"
        )


    # ==================================================
    # FIXED PLAN VALIDATION
    # ==================================================

    program_id = None


    if mode == "fixed":

        if payload.program_id is None:

            raise HTTPException(
                status_code=400,
                detail=(
                    "program_id is required "
                    "when mode='fixed'"
                )
            )


        program = (
            db.query(
                TrafficLightProgram
            )
            .filter(
                TrafficLightProgram.id
                == payload.program_id
            )
            .first()
        )


        if not program:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Traffic light program "
                    "not found"
                )
            )


        # ==============================================
        # IMPORTANT:
        # PROGRAM AND PLAN MUST BELONG TO SAME
        # INTERSECTION
        # ==============================================

        if (
            program.intersection_id
            != payload.intersection_id
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Intersection mismatch: "
                    f"Traffic Signal Program "
                    f"{program.id} belongs to "
                    f"Intersection "
                    f"{program.intersection_id}, "
                    f"but the Traffic Plan was "
                    f"assigned to Intersection "
                    f"{payload.intersection_id}."
                )
            )


        program_id = program.id


    # ==================================================
    # ADAPTIVE PLAN VALIDATION
    # ==================================================

    elif mode == "adaptive":

        # Adaptive plans do not use a fixed
        # traffic signal program.

        program_id = None


    # ==================================================
    # CREATE PLAN
    # ==================================================

    item = TrafficPlan(

        name=payload.name,

        description=payload.description,

        intersection_id=(
            payload.intersection_id
        ),

        mode=mode,

        program_id=program_id,

        options=payload.options
    )


    db.add(item)

    db.commit()

    db.refresh(item)


    return item


# ======================================================
# LIST TRAFFIC PLANS
# ======================================================

@router.get(
    "",
    response_model=list[TrafficPlanRead],
    dependencies=[Depends(get_current_user)]
)
def list_plans(
    db: Session = Depends(get_db)
):

    return (
        db.query(TrafficPlan)
        .order_by(
            TrafficPlan.id.desc()
        )
        .all()
    )


# ======================================================
# GET ONE TRAFFIC PLAN
# ======================================================

@router.get(
    "/{plan_id}",
    response_model=TrafficPlanRead,
    dependencies=[Depends(get_current_user)]
)
def get_plan(
    plan_id: int,
    db: Session = Depends(get_db)
):

    item = (
        db.query(TrafficPlan)
        .filter(
            TrafficPlan.id
            == plan_id
        )
        .first()
    )


    if not item:

        raise HTTPException(
            status_code=404,
            detail="Traffic plan not found"
        )


    return item


# ======================================================
# DELETE TRAFFIC PLAN
# ======================================================

@router.delete(
    "/{plan_id}",
    dependencies=[Depends(require_administrator)]
)
def delete_plan(
    plan_id: int,
    db: Session = Depends(get_db)
):

    item = (
        db.query(TrafficPlan)
        .filter(
            TrafficPlan.id
            == plan_id
        )
        .first()
    )


    if not item:

        raise HTTPException(
            status_code=404,
            detail="Traffic plan not found"
        )


    db.delete(item)

    db.commit()


    return {
        "deleted": True,
        "id": plan_id
    }