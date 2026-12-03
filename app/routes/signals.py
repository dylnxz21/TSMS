from fastapi import APIRouter, Depends

from app.schemas.signal_optimization import (
    SignalOptimizationRequest,
    SignalOptimizationResponse
)
from app.services.signal_optimizer import optimize_signal_timing
from app.services.auth_dependencies import require_administrator


router = APIRouter(
    prefix="/signals",
    tags=["Signal Optimization Engine"]
)


@router.post(
    "/optimize",
    response_model=SignalOptimizationResponse,
    dependencies=[Depends(require_administrator)]
)
def optimize_signals(
    request: SignalOptimizationRequest
):
    result = optimize_signal_timing(
        north=request.north,
        south=request.south,
        east=request.east,
        west=request.west,
        cycle_time=request.cycle_time,
        all_red=request.all_red
    )

    return result