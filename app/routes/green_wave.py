from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.db import get_db

from app.models.road_connection import RoadConnection
from app.models.traffic_plan import TrafficPlan
from app.models.traffic_light_program import TrafficLightProgram

from app.schemas.green_wave import (
    GreenWaveRequest,
    GreenWaveResponse
)

from app.services.green_wave import activate_green_wave
from app.services.route_optimizer import dijkstra_route

from app.services.auth_dependencies import require_analyst


router = APIRouter(
    prefix="/emergency",
    tags=["Emergency Green Wave"]
)


@router.post(
    "/green-wave",
    response_model=GreenWaveResponse,
    dependencies=[Depends(require_analyst)]
)
def create_green_wave(
    request: GreenWaveRequest,
    db: Session = Depends(get_db)
):

    # ==================================================
    # 1. VALIDATE START AND DESTINATION
    # ==================================================

    if (
        request.start_intersection_id
        ==
        request.destination_intersection_id
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                "Start and destination intersections "
                "must be different"
            )
        )


    # ==================================================
    # 2. LOAD ROAD NETWORK
    # ==================================================

    road_connections = (
        db.query(
            RoadConnection
        )
        .all()
    )


    if not road_connections:

        raise HTTPException(
            status_code=404,
            detail="No road network connections found"
        )


    # ==================================================
    # 3. PB14 - FIND BEST ROUTE USING DIJKSTRA
    # ==================================================

    route_result = dijkstra_route(
        road_connections,
        request.start_intersection_id,
        request.destination_intersection_id
    )


    route = route_result.get(
        "best_route",
        []
    )


    if not route:

        raise HTTPException(
            status_code=404,
            detail=(
                "No route found between the selected "
                "start and destination intersections"
            )
        )


    # ==================================================
    # 4. VALIDATE TRAFFIC PLAN COUNT
    # ==================================================

    if (
        len(request.traffic_plan_ids)
        !=
        len(route)
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                f"Dijkstra selected route {route}. "
                f"This route contains {len(route)} intersections, "
                f"so exactly {len(route)} Traffic Plan IDs "
                "must be provided."
            )
        )


    # ==================================================
    # 5. VALIDATE ROUTE DIRECTIONS
    # ==================================================
    #
    # Number of route directions must equal number
    # of road segments.
    #
    # Example:
    #
    # route = [1, 3, 6, 5]
    #
    # road segments:
    #
    # 1 -> 3
    # 3 -> 6
    # 6 -> 5
    #
    # Therefore:
    #
    # route_directions must contain 3 values.
    # ==================================================

    expected_direction_count = (
        len(route) - 1
    )


    if (
        len(request.route_directions)
        !=
        expected_direction_count
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                f"Dijkstra selected route {route}. "
                f"This route contains "
                f"{expected_direction_count} road segments, "
                f"so exactly "
                f"{expected_direction_count} route directions "
                "must be provided."
            )
        )


    # ==================================================
    # 6. NORMALIZE AND VALIDATE DIRECTIONS
    # ==================================================

    route_directions = [
        str(
            direction
        ).upper().strip()

        for direction
        in request.route_directions
    ]


    for direction in route_directions:

        if direction not in (
            "NS",
            "EW"
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid route direction "
                    f"'{direction}'. "
                    "Route directions must be NS or EW."
                )
            )


    # ==================================================
    # 7. LOAD TRAFFIC PLANS AND SIGNAL PROGRAMS
    # ==================================================

    programs_by_intersection = {}


    for (
        intersection_id,
        traffic_plan_id
    ) in zip(
        route,
        request.traffic_plan_ids
    ):

        # ----------------------------------------------
        # FIND TRAFFIC PLAN
        # ----------------------------------------------

        plan = (
            db.query(
                TrafficPlan
            )
            .filter(
                TrafficPlan.id
                ==
                traffic_plan_id
            )
            .first()
        )


        if not plan:

            raise HTTPException(
                status_code=404,
                detail=(
                    f"Traffic Plan "
                    f"{traffic_plan_id} not found"
                )
            )


        # ----------------------------------------------
        # PLAN MUST BELONG TO ROUTE INTERSECTION
        # ----------------------------------------------

        if (
            plan.intersection_id
            !=
            intersection_id
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Traffic Plan "
                    f"{traffic_plan_id} "
                    f"does not belong to "
                    f"Intersection "
                    f"{intersection_id}"
                )
            )


        # ----------------------------------------------
        # GREEN WAVE CURRENTLY REQUIRES FIXED PLANS
        # ----------------------------------------------

        if (
            str(
                plan.mode
            ).lower()
            !=
            "fixed"
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Traffic Plan "
                    f"{traffic_plan_id} "
                    f"for Intersection "
                    f"{intersection_id} "
                    f"is '{plan.mode}'. "
                    "A fixed Traffic Plan is required "
                    "for green-wave signal-wait estimation."
                )
            )


        # ----------------------------------------------
        # FIXED PLAN MUST HAVE PROGRAM
        # ----------------------------------------------

        if (
            plan.program_id
            is None
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Traffic Plan "
                    f"{traffic_plan_id} "
                    "does not have a Traffic Signal Program"
                )
            )


        # ----------------------------------------------
        # FIND TRAFFIC SIGNAL PROGRAM
        # ----------------------------------------------

        program = (
            db.query(
                TrafficLightProgram
            )
            .filter(
                TrafficLightProgram.id
                ==
                plan.program_id
            )
            .first()
        )


        if not program:

            raise HTTPException(
                status_code=404,
                detail=(
                    f"Traffic Signal Program "
                    f"{plan.program_id} not found"
                )
            )


        # ----------------------------------------------
        # PROGRAM MUST BELONG TO SAME INTERSECTION
        # ----------------------------------------------

        if (
            program.intersection_id
            !=
            intersection_id
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Traffic Signal Program "
                    f"{program.id} "
                    f"does not belong to "
                    f"Intersection "
                    f"{intersection_id}"
                )
            )


        # ----------------------------------------------
        # STORE SIGNAL PHASES
        # ----------------------------------------------

        programs_by_intersection[
            intersection_id
        ] = (
            program.phases
        )


    # ==================================================
    # 8. PB17 - RUN GREEN WAVE ROUTE SIMULATION
    # ==================================================

    result = activate_green_wave(

        emergency_vehicle_type=
            request.emergency_vehicle_type,

        route=
            route,

        route_directions=
            route_directions,

        priority_duration=
            request.priority_duration,

        road_connections=
            road_connections,

        programs_by_intersection=
            programs_by_intersection,

        traffic_plan_ids=
            request.traffic_plan_ids
    )


    # ==================================================
    # 9. HANDLE GREEN-WAVE FAILURE
    # ==================================================

    if (
        result.get(
            "status"
        )
        ==
        "failed"
    ):

        raise HTTPException(
            status_code=400,
            detail=result.get(
                "message",
                "Green-wave simulation failed"
            )
        )


    # ==================================================
    # 10. RETURN RESULT
    # ==================================================

    return result