from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.services.deps import get_db

from app.models.intersection import Intersection
from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram
from app.models.scenario import Scenario
from app.models.simulation_result import SimulationResult
from app.models.event import Event

from app.simulation.simple_engine_events import run_simulation_with_events
from app.simulation.adaptive_ml_engine import run_adaptive_ml_simulation

router = APIRouter(prefix="/simulate", tags=["Simulation"])


def _load_core_entities(intersection_id: int, plan_id: int, scenario_id: int, db: Session):
    intersection = db.query(Intersection).filter(Intersection.id == intersection_id).first()
    if not intersection:
        raise HTTPException(status_code=404, detail="Intersection not found")

    plan = db.query(TrafficPlan).filter(TrafficPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Traffic plan not found")

    scenario = db.query(Scenario).filter(Scenario.id == scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    return intersection, plan, scenario


def _load_scenario_events(scenario_id: int, db: Session):
    evs = (
        db.query(Event)
        .filter(Event.scenario_id == scenario_id)
        .order_by(Event.start_time.asc())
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


def _run_for_plan(plan: TrafficPlan, scenario: Scenario, db: Session):
    mode = (plan.mode or "").lower().strip()
    events = _load_scenario_events(scenario.id, db)

    if mode == "fixed":
        if not plan.program_id:
            raise HTTPException(status_code=400, detail="Fixed plan has no program_id")

        program = db.query(TrafficLightProgram).filter(TrafficLightProgram.id == plan.program_id).first()
        if not program:
            raise HTTPException(status_code=404, detail="Traffic light program not found for plan")

        result = run_simulation_with_events(
            duration=scenario.duration,
            phases=program.phases,
            baseline_inflow=scenario.baseline_inflow,
            events=events,
        )

        meta = {
            "plan_mode": "fixed",
            "program_id": program.id,
            "events_count": len(events),
            "has_emergency": any(str(e.get("type", "")).lower() == "emergency" for e in events),
        }
        return result, meta

    elif mode == "adaptive":
        result = run_adaptive_ml_simulation(
            duration=scenario.duration,
            baseline_inflow=scenario.baseline_inflow,
            options=plan.options or {},
        )

        meta = {
            "plan_mode": "adaptive",
            "program_id": None,
            "events_count": len(events),
            "has_emergency": any(str(e.get("type", "")).lower() == "emergency" for e in events),
        }
        return result, meta

    else:
        raise HTTPException(status_code=400, detail="Unknown plan mode (must be 'fixed' or 'adaptive')")


@router.post("/run")
def simulate_run(intersection_id: int, plan_id: int, scenario_id: int, db: Session = Depends(get_db)):
    intersection, plan, scenario = _load_core_entities(intersection_id, plan_id, scenario_id, db)

    result, meta = _run_for_plan(plan, scenario, db)

    return {
        "intersection_id": intersection.id,
        "plan_id": plan.id,
        "scenario_id": scenario.id,
        **meta,
        "result": result,
    }


@router.post("/run-and-save")
def simulate_run_and_save(intersection_id: int, plan_id: int, scenario_id: int, db: Session = Depends(get_db)):
    intersection, plan, scenario = _load_core_entities(intersection_id, plan_id, scenario_id, db)

    result, meta = _run_for_plan(plan, scenario, db)

    saved = SimulationResult(
        intersection_id=intersection.id,
        plan_id=plan.id,
        scenario_id=scenario.id,
        result_data=result,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)

    return {
        "saved_result_id": saved.id,
        "intersection_id": intersection.id,
        "plan_id": plan.id,
        "scenario_id": scenario.id,
        **meta,
        "result": result,
    }