from fastapi import APIRouter, HTTPException

from app.schemas.green_wave import GreenWaveRequest, GreenWaveResponse
from app.services.green_wave import activate_green_wave

router = APIRouter(prefix="/emergency", tags=["Emergency Green Wave"])


@router.post("/green-wave", response_model=GreenWaveResponse)
def create_green_wave(request: GreenWaveRequest):
    result = activate_green_wave(
        emergency_vehicle_type=request.emergency_vehicle_type,
        route=request.route,
        priority_duration=request.priority_duration
    )

    if result["status"] == "failed":
        raise HTTPException(status_code=400, detail=result["message"])

    return {
        "emergency_vehicle_type": request.emergency_vehicle_type,
        "green_wave_route": result["green_wave_route"],
        "priority_duration": request.priority_duration,
        "affected_intersections": result["affected_intersections"],
        "status": result["status"],
        "message": result["message"]
    }