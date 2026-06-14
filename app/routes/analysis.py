from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db
from app.schemas.analysis import ComparePlansRequest, PlanComparisonRow

from app.models.intersection import Intersection
from app.models.scenario import Scenario
from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.models.simulation_result import SimulationResult

from app.simulation.simple_engine import run_simulation

router = APIRouter(prefix="/analysis", tags=["Analysis"])

@router.post("/compare-plans", response_model=list[PlanComparisonRow])
def compare_plans(payload: ComparePlansRequest, db: Session = Depends(get_db)):
    # Validate intersection + scenario
    intersection = db.query(Intersection).filter(Intersection.id == payload.intersection_id).first()
    if not intersection:
        raise HTTPException(status_code=404, detail="Intersection not found")

    scenario = db.query(Scenario).filter(Scenario.id == payload.scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    # Load plans
    plans = db.query(TrafficPlan).filter(TrafficPlan.id.in_(payload.plan_ids)).all()
    if len(plans) != len(set(payload.plan_ids)):
        raise HTTPException(status_code=404, detail="One or more plan_ids not found")

    rows = []

    for plan in plans:
        if plan.mode != "fixed":
            raise HTTPException(status_code=400, detail=f"Plan {plan.id} is not fixed (adaptive comes next)")

        if not plan.program_id:
            raise HTTPException(status_code=400, detail=f"Plan {plan.id} has no program_id")

        program = db.query(TrafficLightProgram).filter(TrafficLightProgram.id == plan.program_id).first()
        if not program:
            raise HTTPException(status_code=404, detail=f"Traffic light program not found for plan {plan.id}")

        result = run_simulation(
            duration=scenario.duration,
            phases=program.phases,
            baseline_inflow=scenario.baseline_inflow,
        )

        throughput = int(result["throughput"])
        avg_delay = float(result["avg_delay_seconds"])
        avg_queue = float(result["avg_queue_length"])

        saved_id = None
        if payload.save_results:
            saved = SimulationResult(
                intersection_id=payload.intersection_id,
                plan_id=plan.id,
                scenario_id=payload.scenario_id,
                result_data=result,
            )
            db.add(saved)
            db.commit()
            db.refresh(saved)
            saved_id = saved.id

        rows.append({
            "plan_id": plan.id,
            "plan_name": plan.name,
            "saved_result_id": saved_id,
            "throughput": throughput,
            "avg_delay_seconds": avg_delay,
            "avg_queue_length": avg_queue,
        })

    # --- Scoring / ranking ---
    # Lower delay/queue is better; higher throughput is better.
    # We'll score using normalized values.
    delays = [r["avg_delay_seconds"] for r in rows]
    queues = [r["avg_queue_length"] for r in rows]
    thrus  = [r["throughput"] for r in rows]

    def norm_low_better(x, xs):
        mn, mx = min(xs), max(xs)
        if mx == mn:
            return 1.0
        return (mx - x) / (mx - mn)  # higher is better

    def norm_high_better(x, xs):
        mn, mx = min(xs), max(xs)
        if mx == mn:
            return 1.0
        return (x - mn) / (mx - mn)

    for r in rows:
        s_delay = norm_low_better(r["avg_delay_seconds"], delays)
        s_queue = norm_low_better(r["avg_queue_length"], queues)
        s_thru  = norm_high_better(r["throughput"], thrus)

        score = (payload.w_delay * s_delay) + (payload.w_queue * s_queue) + (payload.w_throughput * s_thru)
        r["score"] = round(score, 5)

    # rank descending by score
    rows_sorted = sorted(rows, key=lambda x: x["score"], reverse=True)
    for idx, r in enumerate(rows_sorted, start=1):
        r["rank"] = idx

    return rows_sorted