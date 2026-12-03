from app.services import sumo_service
from app.services.auth_dependencies import get_current_user
from app.services.sumo_service import (
    request_sumo_signal_priority,
    get_sumo_priority_status
)
from app.services.sumo_service import inspect_sumo_priority_movement
from app.services.sumo_service import (
    set_sumo_auto_priority,
    get_sumo_auto_priority_status
)
from app.services.sumo_service import reroute_live_sumo_vehicle
from fastapi import APIRouter, HTTPException
from app.services.sumo_service import add_sumo_test_emergency_vehicle
from fastapi import Depends
from app.services.sumo_service import get_live_sumo_road
from sqlalchemy.orm import Session
from app.db import get_db
from pydantic import BaseModel, Field
from app.services.sumo_service import (
    set_adaptive_mode,
    get_adaptive_status
)

from app.services.sumo_service import (
    run_sumo_simulation,
    start_interactive_sumo,
    step_interactive_sumo,
    pause_interactive_sumo,
    resume_interactive_sumo,
    stop_interactive_sumo,
    get_interactive_sumo_status
)


router = APIRouter(
    prefix="/sumo",
    tags=["SUMO Traffic Simulation"],
    dependencies=[Depends(get_current_user)]
)


class SumoSimulationRequest(BaseModel):
    duration: int = Field(default=60, ge=1, le=600)


# Existing simulation endpoint
@router.post("/simulate")
def simulate_sumo(request: SumoSimulationRequest):
    try:
        return run_sumo_simulation(
            duration=request.duration
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# Handle interactive simulation errors
def execute_sumo_action(action):
    try:
        return action()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )



@router.post("/start")
def start_sumo(
    mode: str = "fixed",
    scenario: str = "medium"
):
    return execute_sumo_action(
        lambda: start_interactive_sumo(
            gui=True,
            mode=mode,
            scenario=scenario
        )
    )



# Advance simulation by one step
@router.post("/step")
def step_sumo():
    return execute_sumo_action(
        step_interactive_sumo
    )


# Pause simulation
@router.post("/pause")
def pause_sumo():
    return execute_sumo_action(
        pause_interactive_sumo
    )


# Resume simulation
@router.post("/resume")
def resume_sumo():
    return execute_sumo_action(
        resume_interactive_sumo
    )


# Stop simulation
@router.post("/stop")
def stop_sumo():
    return execute_sumo_action(
        stop_interactive_sumo
    )


# Get current simulation status
@router.get("/status")
def sumo_status():
    return get_interactive_sumo_status()

# ======================================================
# SUMO TRAFFIC LIGHT ROUTES
# ======================================================

from app.services.sumo_service import (
    get_sumo_traffic_lights,
    get_sumo_traffic_light,
    change_sumo_traffic_light_phase
)


@router.get("/traffic-lights")
def list_sumo_traffic_lights():
    return execute_sumo_action(
        get_sumo_traffic_lights
    )


@router.get("/traffic-lights/{traffic_light_id}")
def read_sumo_traffic_light(traffic_light_id: str):
    try:
        return get_sumo_traffic_light(
            traffic_light_id
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )


class TrafficLightPhaseRequest(BaseModel):
    phase_index: int = Field(ge=0)


@router.post("/traffic-lights/{traffic_light_id}/phase")
def update_sumo_traffic_light_phase(
    traffic_light_id: str,
    request: TrafficLightPhaseRequest
):
    try:
        return change_sumo_traffic_light_phase(
            traffic_light_id,
            request.phase_index
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )


from app.services.sumo_service import (
    get_sumo_traffic_light_phases
)


@router.get("/traffic-lights/{traffic_light_id}/phases")
def read_sumo_traffic_light_phases(
    traffic_light_id: str
):
    try:
        return get_sumo_traffic_light_phases(
            traffic_light_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )

from app.services.sumo_service import set_sumo_fixed_plan


class FixedTrafficPlanRequest(BaseModel):
    green_phase_0: int = Field(ge=5, le=120)
    green_phase_2: int = Field(ge=5, le=120)


@router.post("/traffic-lights/{traffic_light_id}/fixed-plan")
def update_sumo_fixed_plan(
    traffic_light_id: str,
    request: FixedTrafficPlanRequest
):
    try:
        return set_sumo_fixed_plan(
            traffic_light_id,
            request.green_phase_0,
            request.green_phase_2
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )
from app.services.sumo_service import get_sumo_command_result


@router.get("/commands/{command_id}")
def read_sumo_command_result(command_id: int):
    try:
        return get_sumo_command_result(command_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        )
@router.post("/adaptive/enable")
def enable_adaptive():
    return set_adaptive_mode(True)


@router.post("/adaptive/disable")
def disable_adaptive():
    return set_adaptive_mode(False)


@router.get("/adaptive/status")
def adaptive_status():
    return get_adaptive_status()
# ======================================================
# SUMO PERFORMANCE ENDPOINT
# ======================================================

@router.get("/performance")
def get_performance():

    return sumo_service.get_sumo_performance()
# ======================================================
# LIVE SUMO ROUTE OPTIMIZATION
# ======================================================

from app.services.sumo_service import optimize_live_sumo_route


class LiveRouteRequest(BaseModel):
    start_intersection_id: str
    destination_intersection_id: str


@router.post("/routes/optimize")
def optimize_sumo_route(request: LiveRouteRequest):
    try:
        result = optimize_live_sumo_route(
            request.start_intersection_id,
            request.destination_intersection_id
        )

        if not result["success"]:
            raise HTTPException(
                status_code=400,
                detail=result["reason"]
            )

        return result

    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )
# ======================================================
# LIVE SUMO VEHICLE INSPECTION
# ======================================================

from app.services.sumo_service import get_live_sumo_vehicles


@router.get("/vehicles")
def list_live_sumo_vehicles():
    return execute_sumo_action(
        get_live_sumo_vehicles
    )
@router.post("/vehicles/{vehicle_id}/reroute")
def reroute_vehicle(
    vehicle_id: str,
    db: Session = Depends(get_db)
):
    try:
        return execute_sumo_action(
            lambda: reroute_live_sumo_vehicle(vehicle_id, db)
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
@router.get("/roads/{edge_id}")
def inspect_sumo_road(edge_id: str):
    try:
        return execute_sumo_action(
            lambda: get_live_sumo_road(edge_id)
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
@router.get("/priority/movement")
def inspect_priority_movement(
    traffic_light_id: str,
    incoming_edge: str,
    outgoing_edge: str
):
    try:
        return execute_sumo_action(
            lambda: inspect_sumo_priority_movement(
                traffic_light_id,
                incoming_edge,
                outgoing_edge
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
@router.post("/priority/request")
def request_signal_priority(
    traffic_light_id: str,
    incoming_edge: str,
    outgoing_edge: str,
    priority_duration: float = 15.0,
    vehicle_id: str | None = None
):
    try:
        return execute_sumo_action(
            lambda: request_sumo_signal_priority(
                traffic_light_id,
                incoming_edge,
                outgoing_edge,
                priority_duration,
                vehicle_id=vehicle_id
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) 
@router.get("/priority/status")
def inspect_priority_status():
    return execute_sumo_action(get_sumo_priority_status)

@router.post("/emergency/test-vehicle")
def insert_test_emergency_vehicle(
    depart_time: float | None = None
):
    try:
        return execute_sumo_action(
            lambda: add_sumo_test_emergency_vehicle(
                depart_time=depart_time
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
@router.post("/priority/automatic")
def configure_automatic_priority(
    enabled: bool,
    early_green: bool = False,
    coordinated: bool = False
):
    return execute_sumo_action(
        lambda: set_sumo_auto_priority(
            enabled,
            early_green=early_green,
            coordinated=coordinated
        )
    )
@router.get("/priority/automatic/status")
def inspect_automatic_priority():
    return execute_sumo_action(
        get_sumo_auto_priority_status
    )
from app.services.sumo_results import get_saved_sumo_results


@router.get("/results/summary")
def saved_sumo_results_summary():
    return get_saved_sumo_results()
@router.get("/priority/arrival-preview")
def emergency_arrival_preview():
    return execute_sumo_action(
        sumo_service.get_sumo_emergency_arrival_preview
    )