
from pathlib import Path
import xml.etree.ElementTree as ET

results_dir = Path("sumo/results")
scenarios = {
    "low": 150,
    "medium": 300,
    "high": 450
}

controllers = {
    "Fixed": "fixed",
    "Adaptive V2": "adaptive",
    "Adaptive V3": "adaptive_v3"
}

for scenario, expected in scenarios.items():
    print(f"\n{scenario.upper()} TRAFFIC — Expected: {expected}")

    for name, mode in controllers.items():
        path = results_dir / f"{scenario}_{mode}_tripinfo.xml"

        if not path.exists():
            print(f"{name}: FILE MISSING")
            continue

        root = ET.parse(path).getroot()
        trips = root.findall("tripinfo")

        completed = sum(
            float(t.get("arrival", "-1")) >= 0
            for t in trips
        )
        unfinished = len(trips) - completed
        missing = expected - len(trips)

        print(
            f"{name}: "
            f"completed={completed}, "
            f"unfinished={unfinished}, "
            f"not_recorded={missing}"
        )
