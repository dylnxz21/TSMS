from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.services.auth_dependencies import require_analyst

from app.schemas.analysis import (
    ComparePlansRequest,
    PlanComparisonRow
)

from app.models.scenario import Scenario
from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.models.simulation_result import SimulationResult
from app.models.event import Event

from app.simulation.simple_engine_events import (
    run_simulation_with_events
)

from app.simulation.adaptive_ml_engine import (
    run_adaptive_ml_simulation
)


router = APIRouter(
    prefix="/analysis",
    tags=["Analysis"]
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
# RUN ONE TRAFFIC PLAN
# ======================================================

def _run_plan(
    plan: TrafficPlan,
    scenario: Scenario,
    db: Session
):
    mode = (
        plan.mode
        or ""
    ).lower().strip()

    events = _load_scenario_events(
        scenario.id,
        db
    )


    # ==================================================
    # FIXED PLAN
    # ==================================================

    if mode == "fixed":

        if not plan.program_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Fixed Plan {plan.id} "
                    "has no program_id."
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
                    f"Traffic Signal Program "
                    f"not found for Plan {plan.id}."
                )
            )


        # ==================================================
        # FIXED PLAN SAFETY CHECK
        # ==================================================
        # Plans from different intersections may be compared,
        # but a fixed plan must still use a signal program
        # belonging to its own intersection.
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


        # Get all-red time from the Traffic Plan
        plan_options = (
            plan.options
            or {}
        )

        all_red = float(
            plan_options.get(
                "all_red",
                0
            )
        )

        result = run_simulation_with_events(
            duration=
                scenario.duration,

            phases=
                program.phases,

            all_red=
                all_red,

            baseline_inflow=
                scenario.baseline_inflow,

            events=
                events,
        )

        return result


    # ==================================================
    # ADAPTIVE PLAN
    # ==================================================

    elif mode == "adaptive":

        result = run_adaptive_ml_simulation(
            duration=scenario.duration,
            baseline_inflow=scenario.baseline_inflow,
            options=plan.options or {},
            events=events,
            log_limit=5,
        )

        return result


    # ==================================================
    # UNKNOWN MODE
    # ==================================================

    else:

        raise HTTPException(
            status_code=400,
            detail=(
                f"Plan {plan.id} has an unknown "
                "mode. Expected 'fixed' or 'adaptive'."
            )
        )


# ======================================================
# COMPARE TRAFFIC PLANS
# ======================================================

@router.post(
    "/compare-plans",
    response_model=list[
        PlanComparisonRow
    ],
    dependencies=[
        Depends(
            require_analyst
        )
    ]
)
def compare_plans(
    payload: ComparePlansRequest,
    db: Session = Depends(
        get_db
    )
):

    # ==================================================
    # VALIDATE SCENARIO
    # ==================================================

    scenario = (
        db.query(Scenario)
        .filter(
            Scenario.id
            == payload.scenario_id
        )
        .first()
    )

    if not scenario:
        raise HTTPException(
            status_code=404,
            detail="Scenario not found"
        )


    # ==================================================
    # REMOVE DUPLICATE PLAN IDS
    # ==================================================

    unique_plan_ids = list(
        dict.fromkeys(
            payload.plan_ids
        )
    )


    if len(unique_plan_ids) < 2:
        raise HTTPException(
            status_code=400,
            detail=(
                "At least two different "
                "Traffic Plans are required."
            )
        )


    # ==================================================
    # LOAD TRAFFIC PLANS
    # ==================================================

    plans = (
        db.query(TrafficPlan)
        .filter(
            TrafficPlan.id.in_(
                unique_plan_ids
            )
        )
        .all()
    )


    if (
        len(plans)
        != len(unique_plan_ids)
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "One or more plan_ids "
                "were not found."
            )
        )


    # ==================================================
    # VALIDATE EACH PLAN HAS AN INTERSECTION
    # ==================================================

    for plan in plans:

        if plan.intersection_id is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Traffic Plan {plan.id} "
                    "has no intersection assigned."
                )
            )


    # ==================================================
    # VALIDATE WEIGHTS
    # ==================================================

    if (
        payload.w_delay < 0
        or payload.w_queue < 0
        or payload.w_throughput < 0
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Comparison weights "
                "cannot be negative."
            )
        )


    # ==================================================
    # RUN EVERY PLAN
    # ==================================================

    rows = []


    for plan in plans:

        try:
            result = _run_plan(
                plan,
                scenario,
                db
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Traffic Plan {plan.id}: {exc}"
            ) from exc


        throughput = int(
            result[
                "throughput"
            ]
        )


        avg_delay = float(
            result[
                "avg_delay_seconds"
            ]
        )


        avg_queue = float(
            result[
                "avg_queue_length"
            ]
        )


        saved_id = None


        # ==================================================
        # SAVE RESULT
        # ==================================================
        # Each plan keeps its OWN intersection_id.
        # ==================================================

        if payload.save_results:

            saved = SimulationResult(
                intersection_id=
                    plan.intersection_id,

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


            saved_id = saved.id


        # ==================================================
        # ADD COMPARISON ROW
        # ==================================================

        rows.append(
            {
                "plan_id":
                    plan.id,

                "plan_name":
                    plan.name,

                "plan_mode":
                    plan.mode,

                "intersection_id":
                    plan.intersection_id,

                "saved_result_id":
                    saved_id,

                "throughput":
                    throughput,

                "avg_delay_seconds":
                    avg_delay,

                "avg_queue_length":
                    avg_queue,
            }
        )


    # ==================================================
    # PREPARE VALUES FOR NORMALIZATION
    # ==================================================

    delays = [
        row[
            "avg_delay_seconds"
        ]
        for row in rows
    ]


    queues = [
        row[
            "avg_queue_length"
        ]
        for row in rows
    ]


    throughputs = [
        row[
            "throughput"
        ]
        for row in rows
    ]


    # ==================================================
    # NORMALIZATION
    # LOWER VALUE = BETTER
    # ==================================================

    def norm_low_better(
        x,
        values
    ):
        minimum = min(
            values
        )

        maximum = max(
            values
        )


        if maximum == minimum:
            return 1.0


        return (
            maximum - x
        ) / (
            maximum - minimum
        )


    # ==================================================
    # NORMALIZATION
    # HIGHER VALUE = BETTER
    # ==================================================

    def norm_high_better(
        x,
        values
    ):
        minimum = min(
            values
        )

        maximum = max(
            values
        )


        if maximum == minimum:
            return 1.0


        return (
            x - minimum
        ) / (
            maximum - minimum
        )


    # ==================================================
    # CALCULATE SCORE FOR EACH PLAN
    # ==================================================

    for row in rows:

        delay_score = (
            norm_low_better(
                row[
                    "avg_delay_seconds"
                ],
                delays
            )
        )


        queue_score = (
            norm_low_better(
                row[
                    "avg_queue_length"
                ],
                queues
            )
        )


        throughput_score = (
            norm_high_better(
                row[
                    "throughput"
                ],
                throughputs
            )
        )


        final_score = (

            payload.w_delay
            * delay_score

            +

            payload.w_queue
            * queue_score

            +

            payload.w_throughput
            * throughput_score
        )


        row[
            "score"
        ] = round(
            final_score,
            5
        )


    # ==================================================
    # SORT HIGHEST SCORE FIRST
    # ==================================================

    rows_sorted = sorted(
        rows,
        key=lambda row:
            row[
                "score"
            ],
        reverse=True
    )


    # ==================================================
    # ASSIGN RANKS
    # ==================================================

    for index, row in enumerate(
        rows_sorted,
        start=1
    ):

        row[
            "rank"
        ] = index


    return rows_sorted