import random
import simpy

DIRECTIONS = ["NS", "EW"]

def ns_base_rate(baseline_inflow: dict) -> float:
    return float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0))

def ew_base_rate(baseline_inflow: dict) -> float:
    return float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))

def multipliers_at_time(t: float, events: list[dict]) -> dict:
    """
    Returns multipliers for NS and EW at time t.
    Event dict format:
      {"start_time": 200, "end_time": 350, "direction":"NS", "intensity":4, "type":"concert"}
    """
    mult = {"NS": 1.0, "EW": 1.0}
    for e in events:
        if e["start_time"] <= t < e["end_time"]:
            d = str(e.get("direction", "NS")).upper()
            if d in mult:
                mult[d] *= float(e.get("intensity", 2))
    return mult

def choose_direction_with_events(baseline_inflow: dict, t: float, events: list[dict]) -> str:
    ns = ns_base_rate(baseline_inflow)
    ew = ew_base_rate(baseline_inflow)
    mult = multipliers_at_time(t, events)
    ns_eff = ns * mult["NS"]
    ew_eff = ew * mult["EW"]
    total = ns_eff + ew_eff
    if total <= 0:
        return random.choice(DIRECTIONS)
    r = random.random() * total
    return "NS" if r < ns_eff else "EW"

def effective_total_rate(baseline_inflow: dict, t: float, events: list[dict]) -> float:
    ns = ns_base_rate(baseline_inflow)
    ew = ew_base_rate(baseline_inflow)
    mult = multipliers_at_time(t, events)
    return (ns * mult["NS"]) + (ew * mult["EW"])

def run_simulation_with_events(duration: int, phases: list[dict], baseline_inflow: dict, events: list[dict]):
    """
    Fixed-phase simulation, but arrivals change over time due to events.
    """
    env = simpy.Environment()

    queues = {"NS": [], "EW": []}  # store arrival times
    served_delays = []
    served_count = 0

    queue_area = 0.0
    last_t = 0.0

    def update_queue_area():
        nonlocal queue_area, last_t
        now = env.now
        dt = now - last_t
        qlen = len(queues["NS"]) + len(queues["EW"])
        queue_area += qlen * dt
        last_t = now

    def vehicle_generator():
        """
        Generate vehicles with time-varying Poisson rate.
        We recompute rate at each step based on active events.
        """
        while True:
            t = env.now
            rate = effective_total_rate(baseline_inflow, t, events)  # vehicles/sec
            if rate <= 0:
                # no traffic: check again after 1 second
                yield env.timeout(1.0)
                update_queue_area()
                continue

            inter = random.expovariate(rate)
            yield env.timeout(inter)
            update_queue_area()

            d = choose_direction_with_events(baseline_inflow, env.now, events)
            queues[d].append(env.now)

    def serve_direction(direction: str, green_time: float):
        nonlocal served_count
        service_time = 2.0
        t_end = env.now + green_time
        while env.now < t_end:
            if queues[direction]:
                update_queue_area()
                arrival_t = queues[direction].pop(0)
                served_delays.append(env.now - arrival_t)
                served_count += 1
                yield env.timeout(service_time)
            else:
                yield env.timeout(0.5)

    def signal_controller():
        while env.now < duration:
            for p in phases:
                if env.now >= duration:
                    break

                phase_name = str(p.get("phase", "")).upper()
                phase_dur = float(p.get("duration", 0))
                if phase_dur <= 0:
                    continue

                if phase_name == "NS_GREEN":
                    yield from serve_direction("NS", phase_dur)
                elif phase_name == "EW_GREEN":
                    yield from serve_direction("EW", phase_dur)
                else:
                    yield env.timeout(phase_dur)

                update_queue_area()

    env.process(vehicle_generator())
    env.process(signal_controller())

    env.run(until=duration)
    update_queue_area()

    avg_delay = sum(served_delays) / len(served_delays) if served_delays else 0.0
    avg_queue_len = queue_area / duration if duration > 0 else 0.0

    return {
        "duration_seconds": duration,
        "throughput": served_count,
        "avg_delay_seconds": round(avg_delay, 3),
        "avg_queue_length": round(avg_queue_len, 3),
        "served_vehicles": len(served_delays),
        "remaining_queue": {"NS": len(queues["NS"]), "EW": len(queues["EW"])},
        "events_used": events,
    }