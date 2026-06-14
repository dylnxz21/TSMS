import random
import simpy

DIRECTIONS = ["NS", "EW"]

def choose_direction(baseline_inflow: dict) -> str:
    ns = float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0))
    ew = float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))
    total = ns + ew
    if total <= 0:
        return random.choice(DIRECTIONS)
    r = random.random() * total
    return "NS" if r < ns else "EW"

def arrival_rate_total(baseline_inflow: dict) -> float:
    return float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0)) + \
           float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))

def run_adaptive_with_emergency(duration: int, baseline_inflow: dict, options: dict):
    env = simpy.Environment()
    queues = {"NS": [], "EW": []}

    served_delays = []
    served_count = 0
    queue_area = 0.0
    last_t = 0.0

    # adaptive options
    min_green = float(options.get("min_green", 10))
    max_green = float(options.get("max_green", 60))
    review_interval = float(options.get("review_interval", 10))
    all_red = float(options.get("all_red", 2))
    service_time = float(options.get("service_time", 2.0))

    # emergency options
    emergency_green = float(options.get("emergency_green", 25))  # how long to keep green corridor
    emergency_active = {"on": False, "direction": None}

    # events
    events = baseline_inflow.get("events", [])
    emergency_events = [
        e for e in events
        if isinstance(e, dict) and str(e.get("type", "")).lower() == "emergency"
    ]

    def update_queue_area():
        nonlocal queue_area, last_t
        now = env.now
        dt = now - last_t
        qlen = len(queues["NS"]) + len(queues["EW"])
        queue_area += qlen * dt
        last_t = now

    def vehicle_generator():
        rate = arrival_rate_total(baseline_inflow)
        if rate <= 0:
            return
        while True:
            inter = random.expovariate(rate)
            yield env.timeout(inter)
            update_queue_area()
            d = choose_direction(baseline_inflow)
            queues[d].append(env.now)

    def emergency_trigger():
        # activate emergency at exact times
        for e in sorted(emergency_events, key=lambda x: float(x.get("time", 0))):
            t = float(e.get("time", 0))
            direction = str(e.get("direction", "NS")).upper()
            if direction not in ["NS", "EW"]:
                direction = "NS"

            if t > duration:
                continue

            # wait until the event time
            yield env.timeout(max(0, t - env.now))
            update_queue_area()

            # activate emergency
            emergency_active["on"] = True
            emergency_active["direction"] = direction

            # keep emergency corridor green for emergency_green seconds
            yield env.timeout(emergency_green)
            update_queue_area()

            # deactivate
            emergency_active["on"] = False
            emergency_active["direction"] = None

    def serve(direction: str, green_time: float):
        nonlocal served_count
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

    def controller():
        while env.now < duration:
            # emergency overrides everything
            if emergency_active["on"]:
                chosen = emergency_active["direction"]
                yield from serve(chosen, review_interval)
                update_queue_area()
                continue

            # normal adaptive decision
            q_ns = len(queues["NS"])
            q_ew = len(queues["EW"])

            if q_ns == 0 and q_ew == 0:
                yield env.timeout(review_interval)
                update_queue_area()
                continue

            chosen = "NS" if q_ns >= q_ew else "EW"

            imbalance = abs(q_ns - q_ew)
            green_time = min_green + imbalance * 1.0
            green_time = max(min_green, min(max_green, green_time))

            yield from serve(chosen, green_time)
            update_queue_area()

            if all_red > 0:
                yield env.timeout(all_red)
                update_queue_area()

    env.process(vehicle_generator())
    env.process(controller())
    env.process(emergency_trigger())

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
        "emergency_events": emergency_events,
        "emergency_options_used": {
            "emergency_green": emergency_green,
            "review_interval": review_interval
        }
    }