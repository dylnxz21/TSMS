import csv
import random
from pathlib import Path

from app.simulation.simple_engine import run_simulation
from app.simulation.adaptive_engine import run_adaptive_simulation


OUTPUT_FILE = Path("app/ml/simulation_dataset.csv")


def random_baseline_inflow():
    return {
        "north": round(random.uniform(0.05, 0.35), 3),
        "south": round(random.uniform(0.05, 0.35), 3),
        "east": round(random.uniform(0.05, 0.25), 3),
        "west": round(random.uniform(0.05, 0.25), 3),
    }


def random_fixed_phases():
    ns_green = random.randint(15, 50)
    ew_green = random.randint(10, 40)
    all_red = random.randint(2, 4)

    return [
        {"phase": "NS_GREEN", "duration": ns_green},
        {"phase": "ALL_RED", "duration": all_red},
        {"phase": "EW_GREEN", "duration": ew_green},
        {"phase": "ALL_RED", "duration": all_red},
    ]


def random_adaptive_options():
    return {
        "min_green": random.randint(8, 15),
        "max_green": random.randint(30, 70),
        "review_interval": random.randint(5, 15),
        "all_red": random.randint(2, 4),
        "service_time": round(random.uniform(1.5, 2.5), 2),
    }


def extract_row(run_type, duration, baseline_inflow, phases, options, result):
    north = baseline_inflow["north"]
    south = baseline_inflow["south"]
    east = baseline_inflow["east"]
    west = baseline_inflow["west"]

    row = {
        "run_type": run_type,
        "duration": duration,
        "north": north,
        "south": south,
        "east": east,
        "west": west,
        "ns_total": round(north + south, 3),
        "ew_total": round(east + west, 3),
        "total_inflow": round(north + south + east + west, 3),

        "ns_green": 0,
        "ew_green": 0,
        "all_red": 0,

        "min_green": 0,
        "max_green": 0,
        "review_interval": 0,
        "service_time": 0,

        "throughput": result["throughput"],
        "avg_delay_seconds": result["avg_delay_seconds"],
        "avg_queue_length": result["avg_queue_length"],
        "remaining_ns": result["remaining_queue"]["NS"],
        "remaining_ew": result["remaining_queue"]["EW"],
    }

    if run_type == "fixed":
        for p in phases:
            phase = p["phase"]
            dur = p["duration"]
            if phase == "NS_GREEN":
                row["ns_green"] = dur
            elif phase == "EW_GREEN":
                row["ew_green"] = dur
            elif phase == "ALL_RED":
                row["all_red"] = dur
    else:
        row["min_green"] = options["min_green"]
        row["max_green"] = options["max_green"]
        row["review_interval"] = options["review_interval"]
        row["all_red"] = options["all_red"]
        row["service_time"] = options["service_time"]

    return row


def generate_dataset(num_fixed=250, num_adaptive=250, duration=600):
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "run_type", "duration",
        "north", "south", "east", "west",
        "ns_total", "ew_total", "total_inflow",
        "ns_green", "ew_green", "all_red",
        "min_green", "max_green", "review_interval", "service_time",
        "throughput", "avg_delay_seconds", "avg_queue_length",
        "remaining_ns", "remaining_ew",
    ]

    rows = []

    for _ in range(num_fixed):
        baseline = random_baseline_inflow()
        phases = random_fixed_phases()

        result = run_simulation(
            duration=duration,
            phases=phases,
            baseline_inflow=baseline,
        )
        rows.append(extract_row("fixed", duration, baseline, phases, {}, result))

    for _ in range(num_adaptive):
        baseline = random_baseline_inflow()
        options = random_adaptive_options()

        result = run_adaptive_simulation(
            duration=duration,
            baseline_inflow=baseline,
            options=options,
        )
        rows.append(extract_row("adaptive", duration, baseline, [], options, result))

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Dataset saved to {OUTPUT_FILE} with {len(rows)} rows.")


if __name__ == "__main__":
    generate_dataset()