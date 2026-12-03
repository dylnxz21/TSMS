import random
import simpy

from app.ml.sim_ml_helper import predict_adaptive_delay


DIRECTIONS = ["NS", "EW"]


# ======================================================
# EMERGENCY EVENT HELPERS
# ======================================================

def is_emergency_event(event: dict) -> bool:
    """
    Returns True when an event represents an emergency vehicle.

    Accepted examples:
    - emergency
    - emergency vehicle
    - emergency_vehicle
    - emergency-vehicle
    """

    event_type = str(
        event.get(
            "type",
            ""
        )
    ).lower().strip()

    event_type = (
        event_type
        .replace("_", " ")
        .replace("-", " ")
    )

    return (
        "emergency"
        in event_type
    )


def get_active_emergency(
    current_time: float,
    events: list[dict]
):
    """
    Find an emergency event that is active at the
    current simulation time.

    If several emergency events are active, the event
    with the highest intensity is given priority.
    """

    active_events = []

    for event in events:

        if not is_emergency_event(
            event
        ):
            continue

        start_time = float(
            event.get(
                "start_time",
                0
            )
        )

        end_time = float(
            event.get(
                "end_time",
                0
            )
        )

        direction = str(
            event.get(
                "direction",
                ""
            )
        ).upper().strip()

        if direction not in DIRECTIONS:
            continue

        if (
            start_time
            <= current_time
            < end_time
        ):

            active_events.append(
                event
            )


    if not active_events:
        return None


    active_events.sort(
        key=lambda event:
            float(
                event.get(
                    "intensity",
                    1
                )
            ),
        reverse=True
    )


    return active_events[0]


# ======================================================
# EVENT TRAFFIC MULTIPLIERS
# ======================================================

def multipliers_at_time(
    current_time: float,
    events: list[dict]
) -> dict:

    multipliers = {
        "NS": 1.0,
        "EW": 1.0
    }


    for event in events:

        start_time = float(
            event.get(
                "start_time",
                0
            )
        )

        end_time = float(
            event.get(
                "end_time",
                0
            )
        )


        if not (
            start_time
            <= current_time
            < end_time
        ):
            continue


        direction = str(
            event.get(
                "direction",
                ""
            )
        ).upper().strip()


        if direction not in DIRECTIONS:
            continue


        # Emergency events represent priority vehicles.
        # They should not automatically multiply normal
        # traffic demand.
        if is_emergency_event(
            event
        ):
            continue


        intensity = float(
            event.get(
                "intensity",
                1
            )
        )


        multipliers[
            direction
        ] *= intensity


    return multipliers


# ======================================================
# BASE DIRECTION RATES
# ======================================================

def get_direction_rates(
    baseline_inflow: dict,
    current_time: float,
    events: list[dict]
):

    ns = (
        float(
            baseline_inflow.get(
                "north",
                0
            )
        )
        +
        float(
            baseline_inflow.get(
                "south",
                0
            )
        )
    )


    ew = (
        float(
            baseline_inflow.get(
                "east",
                0
            )
        )
        +
        float(
            baseline_inflow.get(
                "west",
                0
            )
        )
    )


    multipliers = (
        multipliers_at_time(
            current_time,
            events
        )
    )


    ns *= multipliers[
        "NS"
    ]

    ew *= multipliers[
        "EW"
    ]


    return ns, ew


# ======================================================
# CHOOSE VEHICLE DIRECTION
# ======================================================

def choose_direction(
    baseline_inflow: dict,
    current_time: float,
    events: list[dict]
) -> str:

    ns, ew = get_direction_rates(
        baseline_inflow,
        current_time,
        events
    )


    total = (
        ns
        + ew
    )


    if total <= 0:

        return random.choice(
            DIRECTIONS
        )


    r = (
        random.random()
        * total
    )


    return (
        "NS"
        if r < ns
        else "EW"
    )


# ======================================================
# TOTAL ARRIVAL RATE
# ======================================================

def arrival_rate_total(
    baseline_inflow: dict,
    current_time: float,
    events: list[dict]
) -> float:

    ns, ew = get_direction_rates(
        baseline_inflow,
        current_time,
        events
    )


    return (
        ns
        + ew
    )


# ======================================================
# ADAPTIVE ML SIMULATION
# ======================================================

def run_adaptive_ml_simulation(
    duration: int,
    baseline_inflow: dict,
    options: dict,
    events: list[dict] | None = None,
    log_limit: int | None = 10
):

    if events is None:
        events = []


    env = simpy.Environment()


    queues = {
        "NS": [],
        "EW": []
    }


    served_delays = []

    served_count = 0

    queue_area = 0.0

    last_t = 0.0


    # ==================================================
    # ADAPTIVE PLAN OPTIONS
    # ==================================================

    min_green = float(
        options.get(
            "min_green",
            10
        )
    )


    max_green = float(
        options.get(
            "max_green",
            60
        )
    )


    review_interval = float(
        options.get(
            "review_interval",
            10
        )
    )


    all_red = float(
        options.get(
            "all_red",
            2
        )
    )


    service_time = float(
        options.get(
            "service_time",
            2.0
        )
    )


    # ==================================================
    # ML DELAY PREDICTION
    # ==================================================

    predicted_delay = (
        predict_adaptive_delay(
            duration,
            baseline_inflow,
            options
        )
    )


    # ==================================================
    # ML GREEN-TIME BONUS
    # ==================================================

    def get_ml_bonus():

        if predicted_delay >= 140:
            return 15

        elif predicted_delay >= 100:
            return 10

        elif predicted_delay >= 60:
            return 5

        return 0


    ml_bonus = (
        get_ml_bonus()
    )


    # ==================================================
    # CONTROLLER STATISTICS
    # ==================================================

    review_count = 0

    signal_changes = 0

    review_log = []


    emergency_events_detected = 0

    emergency_preemptions = 0

    emergency_priority_log = []


    detected_emergency_ids = set()


    # ==================================================
    # UPDATE QUEUE AREA
    # ==================================================

    def update_queue_area():

        nonlocal queue_area
        nonlocal last_t


        now = env.now

        dt = (
            now
            - last_t
        )


        qlen = (
            len(
                queues["NS"]
            )
            +
            len(
                queues["EW"]
            )
        )


        queue_area += (
            qlen
            * dt
        )


        last_t = now


    # ==================================================
    # VEHICLE GENERATOR
    # ==================================================

    def vehicle_generator():

        while env.now < duration:

            rate = (
                arrival_rate_total(
                    baseline_inflow,
                    env.now,
                    events
                )
            )


            if rate <= 0:

                yield env.timeout(
                    min(
                        1.0,
                        duration - env.now
                    )
                )

                update_queue_area()

                continue


            inter = (
                random.expovariate(
                    rate
                )
            )


            if (
                env.now
                + inter
                >= duration
            ):

                yield env.timeout(
                    duration
                    - env.now
                )

                break


            yield env.timeout(
                inter
            )


            update_queue_area()


            direction = (
                choose_direction(
                    baseline_inflow,
                    env.now,
                    events
                )
            )


            queues[
                direction
            ].append(
                env.now
            )


    # ==================================================
    # SERVE VEHICLES
    # ==================================================

    def serve_for(
        direction: str,
        period: float
    ):

        nonlocal served_count


        end_time = min(
            env.now
            + period,
            duration
        )


        while env.now < end_time:

            if queues[
                direction
            ]:

                update_queue_area()


                arrival_t = (
                    queues[
                        direction
                    ].pop(0)
                )


                delay = (
                    env.now
                    - arrival_t
                )


                served_delays.append(
                    delay
                )


                served_count += 1


                yield env.timeout(
                    min(
                        service_time,
                        end_time
                        - env.now
                    )
                )


            else:

                yield env.timeout(
                    min(
                        0.5,
                        end_time
                        - env.now
                    )
                )


    # ==================================================
    # CHOOSE BEST NORMAL DIRECTION
    # ==================================================

    def choose_best_direction():

        q_ns = len(
            queues["NS"]
        )

        q_ew = len(
            queues["EW"]
        )


        if (
            q_ns == 0
            and
            q_ew == 0
        ):

            return None


        return (
            "NS"
            if q_ns >= q_ew
            else "EW"
        )


    # ==================================================
    # CALCULATE NORMAL ADAPTIVE GREEN TIME
    # ==================================================

    def calculate_green_time():

        q_ns = len(
            queues["NS"]
        )

        q_ew = len(
            queues["EW"]
        )


        imbalance = abs(
            q_ns
            - q_ew
        )


        green_time = (
            min_green
            + imbalance
            + ml_bonus
        )


        green_time = max(
            min_green,
            min(
                max_green,
                green_time
            )
        )


        return (
            green_time,
            imbalance
        )


    # ==================================================
    # ADAPTIVE TRAFFIC CONTROLLER
    # ==================================================

    def controller():

        nonlocal review_count
        nonlocal signal_changes
        nonlocal emergency_events_detected
        nonlocal emergency_preemptions


        active_direction = None

        active_green_elapsed = 0.0

        current_green_limit = (
            min_green
        )

        current_imbalance = 0


        while env.now < duration:

            update_queue_area()

            review_count += 1


            q_ns = len(
                queues["NS"]
            )

            q_ew = len(
                queues["EW"]
            )


            # ==================================================
            # CHECK FOR ACTIVE EMERGENCY
            # ==================================================

            emergency = (
                get_active_emergency(
                    env.now,
                    events
                )
            )


            if emergency:

                emergency_direction = str(
                    emergency.get(
                        "direction",
                        ""
                    )
                ).upper().strip()


                emergency_id = (
                    emergency.get(
                        "id"
                    )
                )


                emergency_key = (
                    emergency_id
                    if emergency_id is not None
                    else (
                        emergency.get(
                            "start_time"
                        ),
                        emergency.get(
                            "end_time"
                        ),
                        emergency_direction
                    )
                )


                if (
                    emergency_key
                    not in detected_emergency_ids
                ):

                    detected_emergency_ids.add(
                        emergency_key
                    )

                    emergency_events_detected += 1


                signal_change_reason = (
                    "emergency_vehicle_priority"
                )


                # ==============================================
                # EMERGENCY REQUIRES SIGNAL PREEMPTION
                # ==============================================

                if (
                    active_direction
                    != emergency_direction
                ):

                    previous_direction = (
                        active_direction
                    )


                    if (
                        active_direction
                        is not None
                        and
                        all_red > 0
                    ):

                        yield env.timeout(
                            min(
                                all_red,
                                duration
                                - env.now
                            )
                        )

                        update_queue_area()


                    active_direction = (
                        emergency_direction
                    )


                    active_green_elapsed = 0.0


                    (
                        normal_green,
                        current_imbalance
                    ) = calculate_green_time()


                    emergency_remaining = max(
                        0,
                        float(
                            emergency.get(
                                "end_time",
                                env.now
                            )
                        )
                        - env.now
                    )


                    current_green_limit = min(
                        max_green,
                        max(
                            min_green,
                            normal_green,
                            emergency_remaining
                        )
                    )


                    signal_changes += 1

                    emergency_preemptions += 1


                    emergency_priority_log.append(
                        {
                            "time":
                                round(
                                    env.now,
                                    2
                                ),

                            "event_id":
                                emergency_id,

                            "emergency_vehicle_type":
                                emergency.get(
                                    "type"
                                ),

                            "priority_direction":
                                emergency_direction,

                            "previous_direction":
                                previous_direction,

                            "priority_until":
                                emergency.get(
                                    "end_time"
                                ),

                            "reason":
                                "signal_preempted_for_emergency_vehicle"
                        }
                    )


                # ==============================================
                # ALREADY GREEN IN EMERGENCY DIRECTION
                # ==============================================

                else:

                    (
                        normal_green,
                        current_imbalance
                    ) = calculate_green_time()


                    emergency_remaining = max(
                        0,
                        float(
                            emergency.get(
                                "end_time",
                                env.now
                            )
                        )
                        - env.now
                    )


                    current_green_limit = min(
                        max_green,
                        max(
                            current_green_limit,
                            normal_green,
                            emergency_remaining
                        )
                    )


                q_ns = len(
                    queues["NS"]
                )

                q_ew = len(
                    queues["EW"]
                )


                review_log.append(
                    {
                        "time":
                            round(
                                env.now,
                                2
                            ),

                        "action":
                            "emergency_priority",

                        "active_direction":
                            active_direction,

                        "emergency_direction":
                            emergency_direction,

                        "emergency_event_id":
                            emergency_id,

                        "emergency_type":
                            emergency.get(
                                "type"
                            ),

                        "ns_queue":
                            q_ns,

                        "ew_queue":
                            q_ew,

                        "green_limit":
                            round(
                                current_green_limit,
                                2
                            ),

                        "green_elapsed":
                            round(
                                active_green_elapsed,
                                2
                            ),

                        "signal_change_reason":
                            signal_change_reason
                    }
                )


                emergency_end = float(
                    emergency.get(
                        "end_time",
                        duration
                    )
                )


                serve_period = min(
                    review_interval,
                    emergency_end
                    - env.now,
                    duration
                    - env.now
                )


                if serve_period <= 0:
                    continue


                yield from serve_for(
                    active_direction,
                    serve_period
                )


                active_green_elapsed += (
                    serve_period
                )


                # Emergency rules override normal adaptive
                # switching until the emergency event ends.
                continue


            # ==================================================
            # NORMAL ADAPTIVE CONTROL
            # ==================================================

            desired_direction = (
                choose_best_direction()
            )


            signal_change_reason = None


            # ==================================================
            # NO TRAFFIC
            # ==================================================

            if desired_direction is None:

                review_log.append(
                    {
                        "time":
                            round(
                                env.now,
                                2
                            ),

                        "action":
                            "no_traffic",

                        "ns_queue":
                            q_ns,

                        "ew_queue":
                            q_ew
                    }
                )


                yield env.timeout(
                    min(
                        review_interval,
                        duration
                        - env.now
                    )
                )


                continue


            # ==================================================
            # FIRST GREEN SIGNAL
            # ==================================================

            if active_direction is None:

                active_direction = (
                    desired_direction
                )


                active_green_elapsed = 0.0


                (
                    current_green_limit,
                    current_imbalance
                ) = calculate_green_time()


                signal_changes += 1


                signal_change_reason = (
                    "initial_signal_activation"
                )


            # ==================================================
            # CURRENT GREEN HAS REACHED MINIMUM
            # ==================================================

            elif (
                active_green_elapsed
                >= min_green
            ):

                other_direction = (
                    "EW"
                    if active_direction
                    == "NS"
                    else "NS"
                )


                active_queue = len(
                    queues[
                        active_direction
                    ]
                )


                other_queue = len(
                    queues[
                        other_direction
                    ]
                )


                should_switch = False


                # ==============================================
                # RULE 1: OTHER DIRECTION HAS LARGER QUEUE
                # ==============================================

                if (
                    other_queue
                    > active_queue
                ):

                    should_switch = True


                    signal_change_reason = (
                        "other_direction_has_larger_queue"
                    )


                # ==============================================
                # RULE 2: GREEN LIMIT REACHED
                # ==============================================

                elif (
                    active_green_elapsed
                    >= current_green_limit
                ):

                    if other_queue > 0:

                        should_switch = True


                        signal_change_reason = (
                            "green_limit_reached_other_direction_waiting"
                        )


                    else:

                        (
                            current_green_limit,
                            current_imbalance
                        ) = calculate_green_time()


                        active_green_elapsed = 0.0


                        signal_change_reason = (
                            "green_limit_reached_current_direction_extended"
                        )


                # ==============================================
                # SWITCH SIGNAL
                # ==============================================

                if should_switch:

                    if all_red > 0:

                        yield env.timeout(
                            min(
                                all_red,
                                duration
                                - env.now
                            )
                        )


                        update_queue_area()


                    active_direction = (
                        other_direction
                    )


                    active_green_elapsed = 0.0


                    (
                        current_green_limit,
                        current_imbalance
                    ) = calculate_green_time()


                    signal_changes += 1


                    q_ns = len(
                        queues["NS"]
                    )


                    q_ew = len(
                        queues["EW"]
                    )


            # ==================================================
            # RECORD NORMAL TRAFFIC REVIEW
            # ==================================================

            review_log.append(
                {
                    "time":
                        round(
                            env.now,
                            2
                        ),

                    "action":
                        "review_traffic",

                    "active_direction":
                        active_direction,

                    "ns_queue":
                        q_ns,

                    "ew_queue":
                        q_ew,

                    "queue_imbalance":
                        current_imbalance,

                    "ml_bonus_seconds":
                        ml_bonus,

                    "green_limit":
                        round(
                            current_green_limit,
                            2
                        ),

                    "green_elapsed":
                        round(
                            active_green_elapsed,
                            2
                        ),

                    "signal_change_reason":
                        signal_change_reason
                }
            )


            # ==================================================
            # CALCULATE REMAINING GREEN
            # ==================================================

            remaining_green = max(
                0,
                current_green_limit
                - active_green_elapsed
            )


            serve_period = min(
                review_interval,
                remaining_green
            )


            if serve_period <= 0:

                serve_period = min(
                    review_interval,
                    duration
                    - env.now
                )


            # ==================================================
            # SERVE ACTIVE DIRECTION
            # ==================================================

            yield from serve_for(
                active_direction,
                serve_period
            )


            active_green_elapsed += (
                serve_period
            )


    # ======================================================
    # START PROCESSES
    # ======================================================

    env.process(
        vehicle_generator()
    )


    env.process(
        controller()
    )


    # ======================================================
    # RUN SIMULATION
    # ======================================================

    env.run(
        until=duration
    )


    update_queue_area()


    # ======================================================
    # FINAL PERFORMANCE METRICS
    # ======================================================

    avg_delay = (
        sum(
            served_delays
        )
        /
        len(
            served_delays
        )
        if served_delays
        else 0.0
    )


    avg_queue_len = (
        queue_area
        / duration
        if duration > 0
        else 0.0
    )


    # ======================================================
    # SELECT REVIEW LOGS
    # ======================================================

    if log_limit is None:

        logs_to_return = (
            review_log
        )

    else:

        logs_to_return = (
            review_log[
                :log_limit
            ]
        )


    # ======================================================
    # RETURN RESULTS
    # ======================================================

    return {

        "duration_seconds":
            duration,

        "throughput":
            served_count,

        "avg_delay_seconds":
            round(
                avg_delay,
                3
            ),

        "avg_queue_length":
            round(
                avg_queue_len,
                3
            ),

        "served_vehicles":
            len(
                served_delays
            ),

        "remaining_queue": {

            "NS":
                len(
                    queues["NS"]
                ),

            "EW":
                len(
                    queues["EW"]
                )
        },

        "adaptive_options_used": {

            "min_green":
                min_green,

            "max_green":
                max_green,

            "review_interval":
                review_interval,

            "all_red":
                all_red,

            "service_time":
                service_time
        },

        "ml_predicted_delay_used":
            round(
                predicted_delay,
                3
            ),

        "ml_green_time_bonus":
            ml_bonus,

        "adaptive_reviews_count":
            review_count,

        "signal_changes_count":
            signal_changes,

        # ==================================================
        # EMERGENCY PRIORITY RESULTS
        # ==================================================

        "emergency_events_available":
            sum(
                1
                for event in events
                if is_emergency_event(
                    event
                )
            ),

        "emergency_events_detected":
            emergency_events_detected,

        "emergency_signal_preemptions":
            emergency_preemptions,

        "emergency_priority_activated":
            emergency_events_detected > 0,

        "emergency_priority_log":
            emergency_priority_log,

        "review_interval_effect": (
            f"Traffic controller configured "
            f"with a {review_interval}-second "
            f"review interval."
        ),

        "review_logs_returned":
            len(
                logs_to_return
            ),

        "review_log":
            logs_to_return
    }