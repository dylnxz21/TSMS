
import xml.etree.ElementTree as ET
from pathlib import Path

RESULTS = Path("sumo/results")


def analyze(filename):
    path = RESULTS / filename
    root = ET.parse(path).getroot()
    trips = root.findall("tripinfo")

    completed = [
        t for t in trips
        if float(t.get("arrival", "-1")) >= 0
    ]

    def average(attribute):
        if not completed:
            return 0.0
        return sum(
            float(t.get(attribute, "0"))
            for t in completed
        ) / len(completed)

    return {
        "total": len(trips),
        "completed": len(completed),
        "unfinished": len(trips) - len(completed),
        "duration": average("duration"),
        "waiting": average("waitingTime"),
        "time_loss": average("timeLoss")
    }


fixed = analyze("high_fixed_tripinfo.xml")
adaptive = analyze("high_adaptive_tripinfo.xml")

print("\nHIGH TRAFFIC: FIXED VS ADAPTIVE V2")
print("-" * 52)

print(f"{'Metric':<24}{'Fixed':>12}{'Adaptive':>12}")
print("-" * 52)

metrics = [
    ("Completed", "completed"),
    ("Unfinished", "unfinished"),
    ("Avg travel time (s)", "duration"),
    ("Avg waiting time (s)", "waiting"),
    ("Avg time loss (s)", "time_loss")
]

for label, key in metrics:
    print(
        f"{label:<24}"
        f"{fixed[key]:>12.2f}"
        f"{adaptive[key]:>12.2f}"
    )
