from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.road_connection import RoadConnection
from app.schemas.road_connection import (
    RoadConnectionCreate,
    RoadConnectionOut,
    RouteOptimizationRequest
)
from app.services.route_optimizer import dijkstra_route
from app.services.auth_dependencies import (
    get_current_user,
    require_administrator,
    require_analyst
)

router = APIRouter(
    prefix="/network",
    tags=["Network Simulation and Routing"]
)


@router.post(
    "/connections",
    response_model=RoadConnectionOut,
    dependencies=[Depends(require_administrator)]
)
def create_connection(
    connection: RoadConnectionCreate,
    db: Session = Depends(get_db)
):
    new_connection = RoadConnection(**connection.model_dump())

    db.add(new_connection)
    db.commit()
    db.refresh(new_connection)

    return new_connection


@router.get(
    "/connections",
    response_model=list[RoadConnectionOut],
    dependencies=[Depends(get_current_user)]
)
def get_connections(
    db: Session = Depends(get_db)
):
    return db.query(RoadConnection).all()


@router.post(
    "/routes/optimize",
    dependencies=[Depends(require_analyst)]
)
def optimize_route(
    request: RouteOptimizationRequest,
    db: Session = Depends(get_db)
):
    connections = db.query(RoadConnection).all()

    if not connections:
        raise HTTPException(
            status_code=404,
            detail="No road connections found"
        )

    result = dijkstra_route(
        connections,
        request.start_intersection_id,
        request.destination_intersection_id
    )

    # No route exists between the selected intersections
    if not result["best_route"]:
        return {
            "start_intersection": request.start_intersection_id,
            "destination_intersection": request.destination_intersection_id,
            "best_route": [],
            "total_cost": None,
            "reason": "No route found between the selected intersections"
        }

    # Route successfully found
    return {
        "start_intersection": request.start_intersection_id,
        "destination_intersection": request.destination_intersection_id,
        "best_route": result["best_route"],
        "total_cost": result["total_cost"],
        "reason": (
            "Lowest combined travel time, queue length, "
            "and average delay"
        )
    }
@router.post(
    "/simulate",
    dependencies=[Depends(require_analyst)]
)
def simulate_network(
    db: Session = Depends(get_db)
):
    connections = db.query(RoadConnection).all()

    if not connections:
        raise HTTPException(
            status_code=404,
            detail="No road network connections found"
        )

    total_travel_time = sum(
        c.travel_time for c in connections
    )

    total_queue = sum(
        c.queue_length for c in connections
    )

    total_delay = sum(
        c.average_delay for c in connections
    )

    bottleneck = max(
        connections,
        key=lambda c: c.queue_length + c.average_delay
    )

    return {
        "network_connections": len(connections),
        "network_total_travel_time": total_travel_time,
        "network_total_queue": total_queue,
        "network_average_delay": round(
            total_delay / len(connections),
            2
        ),
        "bottleneck_connection": {
            "from_intersection": bottleneck.from_intersection_id,
            "to_intersection": bottleneck.to_intersection_id,
            "queue_length": bottleneck.queue_length,
            "average_delay": bottleneck.average_delay
        }
    }