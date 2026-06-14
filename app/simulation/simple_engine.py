import random
import simpy

# We simulate 2 directions: NS and EW
DIRECTIONS = ["NS", "EW"]

def choose_direction(baseline_inflow: dict) -> str:
    """
    baseline_inflow example:
      {"north": 0.25, "south": 0.25, "east": 0.15, "west": 0.15}
    We'll convert to NS vs EW weight.
    """
    ns = float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0))
    ew = float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))
    total = ns + ew
    if total <= 0:
        return random.choice(DIRECTIONS)
    r = random.random() * total
    return "NS" if r < ns else "EW"

def arrival_rate_total(baseline_inflow: dict) -> float:
    # total vehicles per second
    return float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0)) + \
           float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))

def run_simulation(duration: int, phases: list[dict], baseline_inflow: dict):
    """
    phases example:
      [{"phase":"NS_GREEN","duration":30}, {"phase":"ALL_RED","duration":2}, ...]
    baseline_inflow: vehicles/second per approach keys north,south,east,west
    """
    env = simpy.Environment()

    # Queues store arrival times
    queues = {
        "NS": [],
        "EW": []
    }

    served_delays = []
    served_count = 0
    queue_area = 0.0  # integral of queue length over time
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
        Generate vehicles with exponential inter-arrival times (Poisson process).
        """
        rate = arrival_rate_total(baseline_inflow)  # vehicles/sec
        if rate <= 0:
            return
        while True:
            # time until next arrival
            inter = random.expovariate(rate)
            yield env.timeout(inter)
            update_queue_area()
            d = choose_direction(baseline_inflow)
            queues[d].append(env.now)

    def serve_direction(direction: str, green_time: float):
        """
        Serve as many vehicles as possible during green_time.
        Assume service time per vehicle = 2 seconds (simple).
        """
        nonlocal served_count
        service_time = 2.0
        t_end = env.now + green_time
        while env.now < t_end:
            if queues[direction]:
                update_queue_area()
                arrival_t = queues[direction].pop(0)
                delay = env.now - arrival_t
                served_delays.append(delay)
                served_count += 1
                yield env.timeout(service_time)
            else:
                # no vehicle, just wait a bit
                yield env.timeout(0.5)

    def signal_controller():
        """
        Cycle through phases and serve queues based on phase.
        """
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
                    # ALL_RED or any other: just wait
                    yield env.timeout(phase_dur)

                update_queue_area()

    # Start processes
    env.process(vehicle_generator())
    env.process(signal_controller())

    # Run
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
    }