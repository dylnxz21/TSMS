import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "sumo" / "results" / "final_baseline"


def analyze_tripinfo(filename):
    """Analyze completed vehicle trips from SUMO."""

    path = RESULTS_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    tree = ET.parse(path)
    root = tree.getroot()

    completed = []
    unfinished = 0

    for trip in root.findall("tripinfo"):
        arrival = float(trip.get("arrival", "-1"))

        if arrival < 0:
            unfinished += 1
            continue
        if trip.get("vaporized", ""):
            continue

        completed.append({
            "id": trip.get("id"),
            "duration": float(trip.get("duration", "0")),
            "waiting": float(trip.get("waitingTime", "0")),
            "time_loss": float(trip.get("timeLoss", "0")),
        })

    count = len(completed)

    def average(field):
        if count == 0:
            return 0.0
        return sum(t[field] for t in completed) / count

    return {
        "completed": count,
        "unfinished": unfinished,
        "average_travel_time": average("duration"),
        "average_waiting_time": average("waiting"),
        "average_time_loss": average("time_loss"),
        "total_completed_waiting": sum(
            t["waiting"] for t in completed
        ),
        "vehicle_ids": {t["id"] for t in completed},
    }


def improvement(fixed, adaptive):
    """Positive percentage means a reduction."""
    if fixed == 0:
        return None

    return (fixed - adaptive) / fixed * 100


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scenario",
        choices=["low", "medium", "high"],
        default="medium"
    )
    args = parser.parse_args()

    fixed_filename = f"{args.scenario}_fixed_tripinfo.xml"
    adaptive_filename = f"{args.scenario}_adaptive_v3_tripinfo.xml"

    fixed = analyze_tripinfo(fixed_filename)
    adaptive = analyze_tripinfo(adaptive_filename)

    print(f"\nScenario: {args.scenario}; comparison: Fixed vs Adaptive V3")
    

    print("\n" + "=" * 75)
    print("TSMS - FIXED VS ADAPTIVE TRAFFIC CONTROL")
    print("=" * 75)

    print(
        f"{'Metric':<28}"
        f"{'Fixed':>14}"
        f"{'Adaptive':>14}"
        f"{'Change':>15}"
    )

    print("-" * 75)

    metrics = [
        ("Average travel time (s)", "average_travel_time"),
        ("Average waiting time (s)", "average_waiting_time"),
        ("Average time loss (s)", "average_time_loss"),
    ]

    for label, key in metrics:
        f = fixed[key]
        a = adaptive[key]
        pct = improvement(f, a)

        change = (
            f"{pct:+.2f}%"
            if pct is not None
            else "N/A"
        )

        print(
            f"{label:<28}"
            f"{f:>14.2f}"
            f"{a:>14.2f}"
            f"{change:>15}"
        )

    print("-" * 75)

    print(
        f"{'Completed trips':<28}"
        f"{fixed['completed']:>14}"
        f"{adaptive['completed']:>14}"
    )

    print(
        f"{'Unfinished trips':<28}"
        f"{fixed['unfinished']:>14}"
        f"{adaptive['unfinished']:>14}"
    )

    print(
        f"{'Total completed waiting (s)':<28}"
        f"{fixed['total_completed_waiting']:>14.2f}"
        f"{adaptive['total_completed_waiting']:>14.2f}"
    )

    common_ids = fixed["vehicle_ids"] & adaptive["vehicle_ids"]
    
    # ==================================================
    # COMPARE VEHICLES COMPLETED IN BOTH EXPERIMENTS
    # ==================================================

    def load_completed_trips(filename):
        path = RESULTS_DIR / filename
        root = ET.parse(path).getroot()

        trips = {}

        for trip in root.findall("tripinfo"):
            arrival = float(trip.get("arrival", "-1"))

            if arrival < 0:
                continue
            if trip.get("vaporized", ""):
                continue

            vehicle_id = trip.get("id")

            trips[vehicle_id] = {
                "duration": float(trip.get("duration", "0")),
                "waiting": float(trip.get("waitingTime", "0")),
                "time_loss": float(trip.get("timeLoss", "0"))
            }

        return trips
    fixed_trips = load_completed_trips(fixed_filename)
    adaptive_trips = load_completed_trips(adaptive_filename)



    common_ids = set(fixed_trips) & set(adaptive_trips)

    print("\n" + "=" * 75)
    print("MATCHED VEHICLE COMPARISON")
    print("=" * 75)

    print(f"Vehicles completed in both runs: {len(common_ids)}")

    if not common_ids:
        print("No matching completed vehicles found.")
        return

    print(
        f"\n{'Metric':<28}"
        f"{'Fixed':>14}"
        f"{'Adaptive':>14}"
        f"{'Change':>15}"
    )

    print("-" * 75)

    matched_metrics = [
        ("Average travel time (s)", "duration"),
        ("Average waiting time (s)", "waiting"),
        ("Average time loss (s)", "time_loss")
    ]

    for label, field in matched_metrics:

        fixed_avg = sum(
            fixed_trips[vehicle_id][field]
            for vehicle_id in common_ids
        ) / len(common_ids)

        adaptive_avg = sum(
            adaptive_trips[vehicle_id][field]
            for vehicle_id in common_ids
        ) / len(common_ids)

        pct = improvement(fixed_avg, adaptive_avg)

        change = (
            f"{pct:+.2f}%"
            if pct is not None
            else "N/A"
        )

        print(
            f"{label:<28}"
            f"{fixed_avg:>14.2f}"
            f"{adaptive_avg:>14.2f}"
            f"{change:>15}"
        )

    print("-" * 75)

    better = sum(
        adaptive_trips[vehicle_id]["duration"]
        < fixed_trips[vehicle_id]["duration"]
        for vehicle_id in common_ids
    )

    worse = sum(
        adaptive_trips[vehicle_id]["duration"]
        > fixed_trips[vehicle_id]["duration"]
        for vehicle_id in common_ids
    )

    equal = len(common_ids) - better - worse

    print("\nIndividual vehicle travel times:")
    print(f"Faster with adaptive: {better}")
    print(f"Slower with adaptive: {worse}")
    print(f"Unchanged: {equal}")


    print("\nCompleted in both experiments:", len(common_ids))

    print("\nInterpretation:")
    print("Positive percentage = lower average time in adaptive mode.")
    print("Negative percentage = higher average time in adaptive mode.")
    print(
        "Completed-trip averages may be affected by different "
        "sets of vehicles finishing within the time limit."
    )


if __name__ == "__main__":
    main()
