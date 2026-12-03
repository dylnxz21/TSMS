from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.services.auth_dependencies import require_analyst

from app.models.intersection import Intersection
from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.models.scenario import Scenario
from app.models.simulation_result import SimulationResult
from app.models.event import Event

from app.simulation.simple_engine_events import (
    run_simulation_with_events
)

from app.simulation.adaptive_ml_engine import (
    run_adaptive_ml_simulation
)


router = APIRouter(
    prefix="/simulate",
    tags=["Simulation"]
)


# ======================================================
# LOAD CORE ENTITIES
# ======================================================

def _load_core_entities(
    plan_id: int,
    scenario_id: int,
    db: Session
):
    # --------------------------------------------------
    # LOAD TRAFFIC PLAN
    # --------------------------------------------------

    plan = (
        db.query(TrafficPlan)
        .filter(
            TrafficPlan.id == plan_id
        )
        .first()
    )

    if not plan:
        raise HTTPException(
            status_code=404,
            detail="Traffic plan not found"
        )


    # --------------------------------------------------
    # GET INTERSECTION AUTOMATICALLY FROM PLAN
    # --------------------------------------------------

    if plan.intersection_id is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Traffic Plan {plan.id} is not assigned "
                "to an intersection."
            )
        )


    intersection = (
        db.query(Intersection)
        .filter(
            Intersection.id
            == plan.intersection_id
        )
        .first()
    )


    if not intersection:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Intersection {plan.intersection_id} "
                f"assigned to Traffic Plan {plan.id} "
                "was not found."
            )
        )


    # --------------------------------------------------
    # LOAD SCENARIO
    # --------------------------------------------------

    scenario = (
        db.query(Scenario)
        .filter(
            Scenario.id == scenario_id
        )
        .first()
    )


    if not scenario:
        raise HTTPException(
            status_code=404,
            detail="Scenario not found"
        )


    return (
        intersection,
        plan,
        scenario
    )


# ======================================================
# LOAD SCENARIO EVENTS
# ======================================================

def _load_scenario_events(
    scenario_id: int,
    db: Session
):
    evs = (
        db.query(Event)
        .filter(
            Event.scenario_id == scenario_id
        )
        .order_by(
            Event.start_time.asc()
        )
        .all()
    )


    events = [
        {
            "id": e.id,
            "type": e.type,
            "start_time": e.start_time,
            "end_time": e.end_time,
            "direction": e.direction,
            "intensity": e.intensity,
            "meta": e.meta,
        }
        for e in evs
    ]


    return events


# ======================================================
# CHECK FOR EMERGENCY EVENTS
# ======================================================

def _has_emergency(
    events: list[dict]
) -> bool:

    return any(
        "emergency" in str(
            event.get(
                "type",
                ""
            )
        ).lower()
        for event in events
    )


# ======================================================
# PARSE REVIEW LOG LIMIT
# ======================================================

def _parse_log_limit(
    log_limit: str
):
    value = str(
        log_limit
    ).lower().strip()


    # User wants all review logs
    if value == "all":
        return None


    try:
        limit = int(
            value
        )


    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                "log_limit must be "
                "5, 10, 20 or 'all'"
            )
        )


    if limit not in [
        5,
        10,
        20
    ]:
        raise HTTPException(
            status_code=400,
            detail=(
                "log_limit must be "
                "5, 10, 20 or 'all'"
            )
        )


    return limit


# ======================================================
# RUN SIMULATION BASED ON PLAN MODE
# ======================================================

def _run_for_plan(
    plan: TrafficPlan,
    scenario: Scenario,
    db: Session,
    log_limit=10
):
    mode = (
        plan.mode
        or ""
    ).lower().strip()


    # --------------------------------------------------
    # LOAD ALL EVENTS FOR THIS SCENARIO
    # --------------------------------------------------

    events = _load_scenario_events(
        scenario.id,
        db
    )


    has_emergency = (
        _has_emergency(
            events
        )
    )


    # ==================================================
    # FIXED TRAFFIC PLAN
    # ==================================================

    if mode == "fixed":

        if not plan.program_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Fixed plan has no program_id"
                )
            )


        program = (
            db.query(
                TrafficLightProgram
            )
            .filter(
                TrafficLightProgram.id
                == plan.program_id
            )
            .first()
        )


        if not program:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Traffic light program "
                    "not found for plan"
                )
            )


        # ==================================================
        # SAFETY CHECK
        # ==================================================
        # Fixed plan and traffic signal program must belong
        # to the same intersection.
        # ==================================================

        if (
            program.intersection_id
            != plan.intersection_id
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Intersection mismatch: "
                    f"Traffic Plan {plan.id} belongs to "
                    f"Intersection {plan.intersection_id}, "
                    f"but Traffic Signal Program "
                    f"{program.id} belongs to "
                    f"Intersection "
                    f"{program.intersection_id}."
                )
            )


        result = (
            run_simulation_with_events(
                duration=
                    scenario.duration,

                phases=
                    program.phases,

                all_red=
                    program.all_red,

                baseline_inflow=
                    scenario.baseline_inflow,

                events=
                    events,
            )
        )

        meta = {
            "plan_mode":
                "fixed",

            "program_id":
                program.id,

            "events_count":
                len(
                    events
                ),

            "has_emergency":
                has_emergency,
        }


        return (
            result,
            meta
        )


    # ==================================================
    # ADAPTIVE TRAFFIC PLAN
    # ==================================================

    elif mode == "adaptive":

        # IMPORTANT:
        # Scenario events are now passed into the
        # adaptive controller.
        #
        # This allows emergency vehicle events to
        # preempt normal adaptive signal logic.
        # ==================================================

        result = (
            run_adaptive_ml_simulation(
                duration=
                    scenario.duration,

                baseline_inflow=
                    scenario.baseline_inflow,

                options=
                    plan.options or {},

                events=
                    events,

                log_limit=
                    log_limit,
            )
        )


        meta = {
            "plan_mode":
                "adaptive",

            "program_id":
                None,

            "events_count":
                len(
                    events
                ),

            "has_emergency":
                has_emergency,
        }


        return (
            result,
            meta
        )


    # ==================================================
    # UNKNOWN PLAN MODE
    # ==================================================

    else:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unknown plan mode "
                "(must be 'fixed' or 'adaptive')"
            )
        )


# ======================================================
# RUN SIMULATION
# ======================================================

@router.post(
    "/run",
    dependencies=[
        Depends(
            require_analyst
        )
    ]
)
def simulate_run(
    plan_id: int,
    scenario_id: int,
    log_limit: str = "10",
    db: Session = Depends(
        get_db
    )
):
    # Intersection is determined automatically
    # from the selected Traffic Plan.

    (
        intersection,
        plan,
        scenario
    ) = _load_core_entities(
        plan_id,
        scenario_id,
        db
    )


    parsed_log_limit = (
        _parse_log_limit(
            log_limit
        )
    )


    result, meta = (
        _run_for_plan(
            plan,
            scenario,
            db,
            parsed_log_limit
        )
    )


    return {
        "intersection_id":
            intersection.id,

        "plan_id":
            plan.id,

        "scenario_id":
            scenario.id,

        **meta,

        "result":
            result,
    }


# ======================================================
# RUN SIMULATION AND SAVE RESULT
# ======================================================

@router.post(
    "/run-and-save",
    dependencies=[
        Depends(
            require_analyst
        )
    ]
)
def simulate_run_and_save(
    plan_id: int,
    scenario_id: int,
    log_limit: str = "10",
    db: Session = Depends(
        get_db
    )
):
    # Intersection is determined automatically
    # from the selected Traffic Plan.

    (
        intersection,
        plan,
        scenario
    ) = _load_core_entities(
        plan_id,
        scenario_id,
        db
    )


    parsed_log_limit = (
        _parse_log_limit(
            log_limit
        )
    )


    result, meta = (
        _run_for_plan(
            plan,
            scenario,
            db,
            parsed_log_limit
        )
    )


    # ==================================================
    # SAVE RESULT TO DATABASE
    # ==================================================

    saved = SimulationResult(
        intersection_id=
            intersection.id,

        plan_id=
            plan.id,

        scenario_id=
            scenario.id,

        result_data=
            result,
    )


    db.add(
        saved
    )


    db.commit()


    db.refresh(
        saved
    )


    return {
        "saved_result_id":
            saved.id,

        "intersection_id":
            intersection.id,

        "plan_id":
            plan.id,

        "scenario_id":
            scenario.id,

        **meta,

        "result":
            result,
    }