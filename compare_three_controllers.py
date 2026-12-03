
from pathlib import Path
import xml.etree.ElementTree as ET

RESULTS_DIR = Path(__file__).resolve().parent / "sumo" / "results"

FILES = {
    "Fixed": "high_fixed_tripinfo.xml",
    "Adaptive V2": "high_adaptive_tripinfo.xml",
    "Weighted V3": "high_adaptive_v3_tripinfo.xml"
}
def load_results(filename):
    path = RESULTS_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    root = ET.parse(path).getroot()
    completed = {}
    unfinished = 0

    for trip in root.findall("tripinfo"):
        if float(trip.get("arrival", "-1")) < 0:
            unfinished += 1
            continue

        vehicle_id = trip.get("id")

        completed[vehicle_id] = {
            "duration": float(trip.get("duration", "0")),
            "waiting": float(trip.get("waitingTime", "0")),
            "time_loss": float(trip.get("timeLoss", "0"))
        }

    return {
        "completed": completed,
        "unfinished": unfinished
    }


def average(trips, field):
    if not trips:
        return 0.0

    return sum(
        trip[field] for trip in trips.values()
    ) / len(trips)


def print_comparison(results, common_ids=None):
    labels = list(results)

    print(
        f"{'Metric':<25}"
        + "".join(f"{label:>16}" for label in labels)
    )
    print("-" * 73)

    for label, field in [
        ("Avg travel time (s)", "duration"),
        ("Avg waiting time (s)", "waiting"),
        ("Avg time loss (s)", "time_loss")
    ]:
        values = []

        for controller in labels:
            trips = results[controller]["completed"]

            if common_ids is not None:
                trips = {
                    vehicle_id: trips[vehicle_id]
                    for vehicle_id in common_ids
                }

            values.append(average(trips, field))

        print(
            f"{label:<25}"
            + "".join(f"{value:>16.2f}" for value in values)
        )


def main():
    results = {
        name: load_results(filename)
        for name, filename in FILES.items()
    }

    print("\n" + "=" * 73)
    print("HIGH TRAFFIC: FIXED VS V2 VS WEIGHTED V3")
    print("=" * 73)

    print(
        f"{'Metric':<25}"
        + "".join(f"{name:>16}" for name in results)
    )
    print("-" * 73)

    for label, key in [
        ("Completed vehicles", "completed"),
        ("Unfinished vehicles", "unfinished")
    ]:
        values = [
            len(data["completed"])
            if key == "completed"
            else data["unfinished"]
            for data in results.values()
        ]

        print(
            f"{label:<25}"
            + "".join(f"{value:>16}" for value in values)
        )

    print("\nOVERALL COMPLETED-TRIP AVERAGES")
    print_comparison(results)

    # Only vehicles that completed all three simulations.
    common_ids = set.intersection(
        *[
            set(data["completed"])
            for data in results.values()
        ]
    )

    print("\n" + "=" * 73)
    print("MATCHED VEHICLES ACROSS ALL THREE CONTROLLERS")
    print("=" * 73)
    print(f"Matching completed vehicles: {len(common_ids)}")

    if not common_ids:
        print("No common completed vehicles found.")
        return

    print_comparison(results, common_ids)

    fixed = results["Fixed"]["completed"]

    for controller in ("Adaptive V2", "Weighted V3"):
        adaptive = results[controller]["completed"]

        faster = sum(
            adaptive[vehicle_id]["duration"]
            < fixed[vehicle_id]["duration"]
            for vehicle_id in common_ids
        )

        slower = sum(
            adaptive[vehicle_id]["duration"]
            > fixed[vehicle_id]["duration"]
            for vehicle_id in common_ids
        )

        unchanged = len(common_ids) - faster - slower

        print(f"\n{controller} compared with Fixed:")
        print(f"Faster vehicles: {faster}")
        print(f"Slower vehicles: {slower}")
        print(f"Unchanged vehicles: {unchanged}")

    print(
        "\nNote: Matched-trip comparisons exclude vehicles "
        "that did not finish in all three runs."
    )


if __name__ == "__main__":
    main()
