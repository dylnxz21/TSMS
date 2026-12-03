import random
import simpy


DIRECTIONS = ["NS", "EW"]


# ======================================================
# BASE ARRIVAL RATES
# ======================================================

def ns_base_rate(
    baseline_inflow: dict
) -> float:

    return (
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


def ew_base_rate(
    baseline_inflow: dict
) -> float:

    return (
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


# ======================================================
# EVENT MULTIPLIERS
# ======================================================

def multipliers_at_time(
    t: float,
    events: list[dict]
) -> dict:

    mult = {
        "NS": 1.0,
        "EW": 1.0
    }

    for e in events:

        if (
            e["start_time"]
            <= t
            < e["end_time"]
        ):

            direction = str(
                e.get(
                    "direction",
                    "NS"
                )
            ).upper()

            if direction in mult:

                mult[
                    direction
                ] *= float(
                    e.get(
                        "intensity",
                        2
                    )
                )

    return mult


# ======================================================
# CHOOSE VEHICLE DIRECTION
# ======================================================

def choose_direction_with_events(
    baseline_inflow: dict,
    t: float,
    events: list[dict]
) -> str:

    ns = ns_base_rate(
        baseline_inflow
    )

    ew = ew_base_rate(
        baseline_inflow
    )

    mult = multipliers_at_time(
        t,
        events
    )

    ns_eff = (
        ns
        * mult["NS"]
    )

    ew_eff = (
        ew
        * mult["EW"]
    )

    total = (
        ns_eff
        + ew_eff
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
        if r < ns_eff
        else "EW"
    )


# ======================================================
# EFFECTIVE TOTAL ARRIVAL RATE
# ======================================================

def effective_total_rate(
    baseline_inflow: dict,
    t: float,
    events: list[dict]
) -> float:

    ns = ns_base_rate(
        baseline_inflow
    )

    ew = ew_base_rate(
        baseline_inflow
    )

    mult = multipliers_at_time(
        t,
        events
    )

    return (
        ns
        * mult["NS"]
    ) + (
        ew
        * mult["EW"]
    )


# ======================================================
# FIXED SIMULATION WITH EVENTS
# ======================================================

def run_simulation_with_events(
    duration: int,
    phases: list[dict],
    all_red: float,
    baseline_inflow: dict,
    events: list[dict]
):

    env = simpy.Environment()

    all_red = float(
        all_red
        if all_red is not None
        else 0
    )

    if all_red < 0:

        raise ValueError(
            "All Red Time cannot be negative."
        )
    queues = {
        "NS": [],
        "EW": []
    }


    served_delays = []

    served_count = 0

    queue_area = 0.0

    last_t = 0.0


    # Fixed-plan statistics
    signal_changes = 0

    completed_phases = 0

    signal_log = []


    # ==================================================
    # VALIDATE PHASES
    # ==================================================

    if not phases:

        raise ValueError(
            "Traffic Signal Program has no phases."
        )


    usable_phase_found = False

    for p in phases:

        green_time = float(
            p.get(
                "green_time",
                0
            )
        )

        yellow_time = float(
            p.get(
                "yellow_time",
                0
            )
        )

        red_time = float(
            p.get(
                "red_time",
                0
            )
        )

        if (
            green_time > 0
            or yellow_time > 0
            or red_time > 0
        ):

            usable_phase_found = True

            break


    if not usable_phase_found:

        raise ValueError(
            "Traffic Signal Program contains no positive signal timings."
        )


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

        while True:

            t = env.now

            rate = (
                effective_total_rate(
                    baseline_inflow,
                    t,
                    events
                )
            )


            if rate <= 0:

                yield env.timeout(
                    1.0
                )

                update_queue_area()

                continue


            inter = (
                random.expovariate(
                    rate
                )
            )


            yield env.timeout(
                inter
            )


            update_queue_area()


            direction = (
                choose_direction_with_events(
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

    def serve_direction(
        direction: str,
        green_time: float
    ):

        nonlocal served_count


        service_time = 2.0


        t_end = min(
            env.now + green_time,
            duration
        )


        while env.now < t_end:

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
                        t_end - env.now
                    )
                )

            else:

                yield env.timeout(
                    min(
                        0.5,
                        t_end - env.now
                    )
                )


    # ==================================================
    # SIGNAL CONTROLLER
    # ==================================================

    def signal_controller():

        nonlocal signal_changes
        nonlocal completed_phases


        while env.now < duration:

            for p in phases:

                if env.now >= duration:

                    break


                direction = str(
                    p.get(
                        "green_direction",
                        ""
                    )
                ).upper()


                phase_name = str(
                    p.get(
                        "phase_name",
                        ""
                    )
                )


                green_time = float(
                    p.get(
                        "green_time",
                        0
                    )
                )


                yellow_time = float(
                    p.get(
                        "yellow_time",
                        0
                    )
                )


                red_time = float(
                    p.get(
                        "red_time",
                        0
                    )
                )


                # --------------------------------------
                # GREEN PHASE
                # --------------------------------------

                if (
                    direction in DIRECTIONS
                    and green_time > 0
                ):

                    signal_changes += 1


                    signal_log.append(
                        {
                            "time":
                                round(
                                    env.now,
                                    2
                                ),

                            "action":
                                "green",

                            "direction":
                                direction,

                            "phase_name":
                                phase_name,

                            "duration":
                                green_time,

                            "ns_queue":
                                len(
                                    queues["NS"]
                                ),

                            "ew_queue":
                                len(
                                    queues["EW"]
                                )
                        }
                    )


                    actual_green = min(
                        green_time,
                        duration - env.now
                    )


                    yield from serve_direction(
                        direction,
                        actual_green
                    )


                    update_queue_area()


                if env.now >= duration:

                    break


                # --------------------------------------
                # YELLOW PHASE
                # --------------------------------------

                if yellow_time > 0:

                    signal_log.append(
                        {
                            "time":
                                round(
                                    env.now,
                                    2
                                ),

                            "action":
                                "yellow",

                            "direction":
                                direction,

                            "duration":
                                yellow_time
                        }
                    )


                    yield env.timeout(
                        min(
                            yellow_time,
                            duration - env.now
                        )
                    )


                    update_queue_area()


                if env.now >= duration:

                    break


                                # --------------------------------------
                # ALL-RED SAFETY CLEARANCE
                # --------------------------------------
                #
                # Both NS and EW are red before the
                # controller switches to the next
                # green direction.
                # --------------------------------------

                if all_red > 0:

                    signal_log.append(
                        {
                            "time":
                                round(
                                    env.now,
                                    2
                                ),

                            "action":
                                "all_red",

                            "direction":
                                "ALL",

                            "duration":
                                all_red
                        }
                    )


                    yield env.timeout(
                        min(
                            all_red,
                            duration - env.now
                        )
                    )


                    update_queue_area()


                completed_phases += 1


                if env.now >= duration:

                    break


    # ======================================================
    # START SIMULATION PROCESSES
    # ======================================================

    env.process(
        vehicle_generator()
    )

    env.process(
        signal_controller()
    )


    # ======================================================
    # RUN SIMULATION
    # ======================================================

    env.run(
        until=duration
    )


    update_queue_area()


    # ======================================================
    # FINAL METRICS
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
    # RETURN RESULT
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


        "fixed_program_used":
            phases,

        "all_red_seconds":
            all_red,


        "signal_changes_count":
            signal_changes,


        "completed_phases_count":
            completed_phases,


        "signal_log_sample":
            signal_log[:20],


        "events_used":
            events
    }