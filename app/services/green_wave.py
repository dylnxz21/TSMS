# ======================================================
# EMERGENCY GREEN WAVE ROUTE SIMULATION
# ======================================================


def _to_float(
    value,
    default=0.0
):
    try:
        return float(value)

    except (
        TypeError,
        ValueError
    ):
        return default


# ======================================================
# ESTIMATE NORMAL SIGNAL WAIT
# ======================================================

def estimate_signal_wait(
    phases,
    direction
):
    """
    Estimate the normal expected waiting time
    at one traffic signal for the specific direction
    used by the emergency vehicle.

    Supported directions:

    NS = North-South
    EW = East-West

    Newer TSMS format:
    {
        "phase_name": "North-South Green",
        "green_direction": "NS",
        "green_time": 30,
        "yellow_time": 3,
        "red_time": 35
    }

    Older format:
    {
        "phase": "NS_GREEN",
        "duration": 30
    }
    """

    if not phases:
        return 0.0


    # ==================================================
    # NORMALIZE DIRECTION
    # ==================================================

    direction = str(
        direction
    ).upper().strip()


    # ==================================================
    # FORMAT 1:
    # Explicit red_time + green_direction
    # ==================================================
    #
    # We now use ONLY the phase matching the direction
    # used by the emergency vehicle.
    #
    # Example:
    #
    # NS red_time = 4
    # EW red_time = 15
    #
    # If direction = NS:
    #
    # expected wait = 4 / 2 = 2 seconds
    #
    # We no longer average NS and EW.
    # ==================================================

    for phase in phases:

        if not isinstance(
            phase,
            dict
        ):
            continue


        phase_direction = str(
            phase.get(
                "green_direction",
                ""
            )
        ).upper().strip()


        if (
            phase_direction
            !=
            direction
        ):
            continue


        if "red_time" in phase:

            red_time = _to_float(
                phase.get(
                    "red_time"
                )
            )


            if red_time >= 0:

                # A vehicle arriving randomly during
                # the red interval waits, on average,
                # half of the red time.

                return (
                    red_time
                    /
                    2.0
                )


    # ==================================================
    # FORMAT 2:
    # Older phase + duration format
    # ==================================================
    #
    # Example:
    #
    # {
    #     "phase": "NS_GREEN",
    #     "duration": 30
    # }
    #
    # For this format, find the green phase belonging
    # to the selected emergency direction.
    # ==================================================

    durations = []

    selected_green_time = None


    for phase in phases:

        if not isinstance(
            phase,
            dict
        ):
            continue


        duration = _to_float(
            phase.get(
                "duration",
                0
            )
        )


        if duration <= 0:
            continue


        durations.append(
            duration
        )


        phase_name = str(
            phase.get(
                "phase",
                phase.get(
                    "phase_name",
                    ""
                )
            )
        ).upper().strip()


        # Example:
        #
        # direction = NS
        # phase_name = NS_GREEN

        if (
            direction in phase_name
            and
            "GREEN" in phase_name
        ):

            selected_green_time = (
                duration
            )


    cycle_time = sum(
        durations
    )


    if (
        cycle_time <= 0
        or
        selected_green_time is None
    ):

        return 0.0


    non_green_time = max(
        cycle_time
        -
        selected_green_time,
        0.0
    )


    # Expected signal delay for random arrivals
    # in a deterministic signal cycle.

    expected_wait = (
        non_green_time ** 2
    ) / (
        2
        *
        cycle_time
    )


    return expected_wait


# ======================================================
# FIND ROAD CONNECTION
# ======================================================

def find_connection(
    road_connections,
    from_id,
    to_id
):

    return next(
        (
            connection

            for connection
            in road_connections

            if (
                connection.from_intersection_id
                ==
                from_id

                and

                connection.to_intersection_id
                ==
                to_id
            )
        ),
        None
    )


# ======================================================
# ACTIVATE GREEN WAVE
# ======================================================

def activate_green_wave(
    emergency_vehicle_type,
    route,
    route_directions,
    priority_duration,
    road_connections,
    programs_by_intersection,
    traffic_plan_ids
):

    # ==================================================
    # VALIDATE ROUTE
    # ==================================================

    if (
        not route
        or
        len(route) < 2
    ):

        return {

            "emergency_vehicle_type":
                emergency_vehicle_type,

            "green_wave_route":
                route,

            "traffic_plan_ids":
                traffic_plan_ids,

            "priority_duration":
                priority_duration,

            "affected_intersections":
                0,

            "road_travel_time_seconds":
                0.0,

            "normal_signal_wait_seconds":
                0.0,

            "green_wave_signal_wait_seconds":
                0.0,

            "estimated_travel_time_before":
                0.0,

            "estimated_travel_time_after":
                0.0,

            "estimated_time_saved_seconds":
                0.0,

            "route_simulation_log":
                [],

            "status":
                "failed",

            "message":
                "Emergency route must contain at least two intersections"
        }


    # ==================================================
    # VALIDATE ROUTE DIRECTIONS
    # ==================================================
    #
    # Number of directions must equal number of roads.
    #
    # Example:
    #
    # Route:
    # 1 -> 3 -> 6 -> 5
    #
    # Roads = 3
    #
    # Directions:
    # ["NS", "EW", "NS"]
    # ==================================================

    expected_direction_count = (
        len(route) - 1
    )


    if (
        not route_directions
        or
        len(route_directions)
        !=
        expected_direction_count
    ):

        return {

            "emergency_vehicle_type":
                emergency_vehicle_type,

            "green_wave_route":
                route,

            "traffic_plan_ids":
                traffic_plan_ids,

            "priority_duration":
                priority_duration,

            "affected_intersections":
                0,

            "road_travel_time_seconds":
                0.0,

            "normal_signal_wait_seconds":
                0.0,

            "green_wave_signal_wait_seconds":
                0.0,

            "estimated_travel_time_before":
                0.0,

            "estimated_travel_time_after":
                0.0,

            "estimated_time_saved_seconds":
                0.0,

            "route_simulation_log":
                [],

            "status":
                "failed",

            "message":
                (
                    f"Route {route} contains "
                    f"{expected_direction_count} road segments, "
                    f"so exactly {expected_direction_count} "
                    "route directions are required"
                )
        }


    # ==================================================
    # NORMALIZE AND VALIDATE DIRECTIONS
    # ==================================================

    normalized_directions = []


    for direction in route_directions:

        normalized_direction = str(
            direction
        ).upper().strip()


        if normalized_direction not in (
            "NS",
            "EW"
        ):

            return {

                "emergency_vehicle_type":
                    emergency_vehicle_type,

                "green_wave_route":
                    route,

                "traffic_plan_ids":
                    traffic_plan_ids,

                "priority_duration":
                    priority_duration,

                "affected_intersections":
                    0,

                "road_travel_time_seconds":
                    0.0,

                "normal_signal_wait_seconds":
                    0.0,

                "green_wave_signal_wait_seconds":
                    0.0,

                "estimated_travel_time_before":
                    0.0,

                "estimated_travel_time_after":
                    0.0,

                "estimated_time_saved_seconds":
                    0.0,

                "route_simulation_log":
                    [],

                "status":
                    "failed",

                "message":
                    (
                        f"Invalid route direction "
                        f"'{direction}'. "
                        "Route directions must be NS or EW"
                    )
            }


        normalized_directions.append(
            normalized_direction
        )


    # ==================================================
    # VALIDATE PRIORITY DURATION
    # ==================================================

    priority_duration_value = _to_float(
        priority_duration
    )


    if priority_duration_value <= 0:

        return {

            "emergency_vehicle_type":
                emergency_vehicle_type,

            "green_wave_route":
                route,

            "traffic_plan_ids":
                traffic_plan_ids,

            "priority_duration":
                priority_duration,

            "affected_intersections":
                0,

            "road_travel_time_seconds":
                0.0,

            "normal_signal_wait_seconds":
                0.0,

            "green_wave_signal_wait_seconds":
                0.0,

            "estimated_travel_time_before":
                0.0,

            "estimated_travel_time_after":
                0.0,

            "estimated_time_saved_seconds":
                0.0,

            "route_simulation_log":
                [],

            "status":
                "failed",

            "message":
                "Priority duration must be greater than zero"
        }


    # ==================================================
    # INITIAL VALUES
    # ==================================================

    road_travel_time = 0.0

    normal_signal_wait = 0.0

    green_wave_signal_wait = 0.0

    normal_elapsed = 0.0

    green_wave_elapsed = 0.0

    route_simulation_log = []


    # ==================================================
    # START INTERSECTION
    # ==================================================

    start_intersection = (
        route[0]
    )


    route_simulation_log.append(
        {

            "step":
                0,

            "intersection_id":
                start_intersection,

            "action":
                "emergency_route_started",

            "normal_elapsed_seconds":
                0.0,

            "green_wave_elapsed_seconds":
                0.0
        }
    )


    # ==================================================
    # SIMULATE ROAD BY ROAD
    # ==================================================

    for index in range(
        len(route) - 1
    ):

        from_id = (
            route[index]
        )

        to_id = (
            route[index + 1]
        )


        # ----------------------------------------------
        # DIRECTION FOR THIS ROAD SEGMENT
        # ----------------------------------------------
        #
        # Example:
        #
        # route = [1, 3]
        # route_directions = ["NS"]
        #
        # index = 0
        # direction = "NS"
        # ----------------------------------------------

        direction = (
            normalized_directions[
                index
            ]
        )


        # ----------------------------------------------
        # FIND ROAD CONNECTION
        # ----------------------------------------------

        connection = find_connection(

            road_connections=
                road_connections,

            from_id=
                from_id,

            to_id=
                to_id
        )


        if not connection:

            return {

                "emergency_vehicle_type":
                    emergency_vehicle_type,

                "green_wave_route":
                    route,

                "traffic_plan_ids":
                    traffic_plan_ids,

                "priority_duration":
                    priority_duration,

                "affected_intersections":
                    len(route),

                "road_travel_time_seconds":
                    round(
                        road_travel_time,
                        2
                    ),

                "normal_signal_wait_seconds":
                    round(
                        normal_signal_wait,
                        2
                    ),

                "green_wave_signal_wait_seconds":
                    round(
                        green_wave_signal_wait,
                        2
                    ),

                "estimated_travel_time_before":
                    round(
                        normal_elapsed,
                        2
                    ),

                "estimated_travel_time_after":
                    round(
                        green_wave_elapsed,
                        2
                    ),

                "estimated_time_saved_seconds":
                    round(
                        normal_elapsed
                        -
                        green_wave_elapsed,
                        2
                    ),

                "route_simulation_log":
                    route_simulation_log,

                "status":
                    "failed",

                "message":
                    (
                        f"No road connection exists "
                        f"from intersection "
                        f"{from_id} to {to_id}"
                    )
            }


        # ----------------------------------------------
        # ROAD TRAVEL
        # ----------------------------------------------

        travel_time = _to_float(
            connection.travel_time
        )


        road_travel_time += (
            travel_time
        )


        normal_elapsed += (
            travel_time
        )


        green_wave_elapsed += (
            travel_time
        )


        route_simulation_log.append(
            {

                "step":
                    index + 1,

                "from_intersection":
                    from_id,

                "to_intersection":
                    to_id,

                "action":
                    "road_travel",

                "emergency_direction":
                    direction,

                "road_travel_time_seconds":
                    round(
                        travel_time,
                        2
                    ),

                "normal_elapsed_seconds":
                    round(
                        normal_elapsed,
                        2
                    ),

                "green_wave_elapsed_seconds":
                    round(
                        green_wave_elapsed,
                        2
                    )
            }
        )


        # ----------------------------------------------
        # ARRIVAL AT NEXT INTERSECTION
        # ----------------------------------------------

        phases = (
            programs_by_intersection.get(
                to_id,
                []
            )
        )


        # ----------------------------------------------
        # DIRECTION-SPECIFIC SIGNAL WAIT
        # ----------------------------------------------
        #
        # OLD:
        #
        # estimate_signal_wait(phases)
        #
        # This averaged NS and EW.
        #
        # NEW:
        #
        # estimate_signal_wait(phases, direction)
        #
        # This uses only the signal phase matching the
        # ambulance's direction.
        # ----------------------------------------------

        normal_wait = (
            estimate_signal_wait(
                phases,
                direction
            )
        )


        # ==================================================
        # APPLY GREEN-WAVE PRIORITY WINDOW
        # ==================================================
        #
        # priority_duration represents the maximum
        # amount of normal signal waiting that can
        # be removed at this upcoming intersection.
        #
        # Example:
        #
        # normal wait = 20 sec
        # priority duration = 60 sec
        #
        # time saved = 20 sec
        # remaining wait = 0 sec
        #
        #
        # normal wait = 80 sec
        # priority duration = 60 sec
        #
        # time saved = 60 sec
        # remaining wait = 20 sec
        # ==================================================

        priority_available = (
            priority_duration_value
        )


        time_saved_at_intersection = min(
            normal_wait,
            priority_available
        )


        green_wave_wait = max(
            normal_wait
            -
            priority_available,
            0.0
        )


        # ----------------------------------------------
        # UPDATE TOTAL SIGNAL WAIT
        # ----------------------------------------------

        normal_signal_wait += (
            normal_wait
        )


        green_wave_signal_wait += (
            green_wave_wait
        )


        # ----------------------------------------------
        # UPDATE ELAPSED JOURNEY TIME
        # ----------------------------------------------

        normal_elapsed += (
            normal_wait
        )


        green_wave_elapsed += (
            green_wave_wait
        )


        # ----------------------------------------------
        # CALCULATE PRIORITY REMAINING
        # ----------------------------------------------

        priority_remaining = max(
            priority_available
            -
            time_saved_at_intersection,
            0.0
        )


        # ----------------------------------------------
        # SIGNAL ARRIVAL LOG
        # ----------------------------------------------

        route_simulation_log.append(
            {

                "step":
                    index + 1,

                "intersection_id":
                    to_id,

                "action":
                    "signal_arrival",

                "emergency_direction":
                    direction,

                "normal_signal_wait_seconds":
                    round(
                        normal_wait,
                        2
                    ),

                "green_wave_signal_wait_seconds":
                    round(
                        green_wave_wait,
                        2
                    ),

                "time_saved_at_intersection_seconds":
                    round(
                        time_saved_at_intersection,
                        2
                    ),

                "priority_duration_seconds":
                    round(
                        priority_duration_value,
                        2
                    ),

                "priority_used_seconds":
                    round(
                        time_saved_at_intersection,
                        2
                    ),

                "priority_remaining_seconds":
                    round(
                        priority_remaining,
                        2
                    ),

                "normal_elapsed_seconds":
                    round(
                        normal_elapsed,
                        2
                    ),

                "green_wave_elapsed_seconds":
                    round(
                        green_wave_elapsed,
                        2
                    ),

                "green_wave_priority":
                    time_saved_at_intersection > 0
            }
        )


    # ==================================================
    # FINAL RESULTS
    # ==================================================

    estimated_before = (
        normal_elapsed
    )


    estimated_after = (
        green_wave_elapsed
    )


    estimated_saved = (
        estimated_before
        -
        estimated_after
    )


    return {

        "emergency_vehicle_type":
            emergency_vehicle_type,

        "green_wave_route":
            route,

        "traffic_plan_ids":
            traffic_plan_ids,

        "priority_duration":
            priority_duration,

        "affected_intersections":
            len(route),

        "estimated_travel_time_before":
            round(
                estimated_before,
                2
            ),

        "estimated_travel_time_after":
            round(
                estimated_after,
                2
            ),

        "estimated_time_saved_seconds":
            round(
                estimated_saved,
                2
            ),

        "route_simulation_log":
            route_simulation_log,

        "status":
            "activated",

        "message":
            (
                f"Green wave route simulation completed "
                f"for {emergency_vehicle_type}. "
                "Emergency signal priority was applied "
                "using the selected route direction at "
                "each upcoming intersection."
            )
    }