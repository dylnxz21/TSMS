from pathlib import Path
import xml.etree.ElementTree as ET
from statistics import mean


RESULTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "sumo"
    / "results"
    / "final_baseline"
)


def get_saved_sumo_results():
    rows = []

    for scenario in ("low", "medium", "high"):
        for mode in ("fixed", "adaptive", "adaptive_v3"):
            filename = f"{scenario}_{mode}_tripinfo.xml"
            path = RESULTS_DIR / filename

            row = {
                "scenario": scenario,
                "control_mode": mode,
                "filename": filename,
            }

            try:
                root = ET.parse(path).getroot()

                if root.tag != "tripinfos":
                    raise ValueError(
                        "Expected a SUMO tripinfos document"
                    )
                completed = []
                unfinished = 0
                vaporized = 0
                unfinished_at_end = 0

                for trip in root.findall("tripinfo"):
                    arrival = float(trip.get("arrival", "-1"))
                    removal_reason = trip.get("vaporized", "")

                    if arrival < 0:
                        if removal_reason in ("", "end"):
                            unfinished += 1

                            if removal_reason == "end":
                                unfinished_at_end += 1
                        else:
                            vaporized += 1
                    elif removal_reason:
                        vaporized += 1
                    else:
                        completed.append(trip)



                def average(attribute):
                    if not completed:
                        return None

                    return round(
                        mean(
                            float(trip.attrib[attribute])
                            for trip in completed
                        ),
                        3,
                    )

                row.update({
                    "status": "available",
                    "completed_trips": len(completed),
                    "unfinished_trips": unfinished,
                    "unfinished_marked_end": unfinished_at_end,
                    "vaporized_trips": vaporized,
                    "mean_trip_duration_seconds": average("duration"),
                    "mean_waiting_seconds": average("waitingTime"),
                    "mean_time_loss_seconds": average("timeLoss"),
                })

            except FileNotFoundError:
                row.update({
                    "status": "missing",
                    "error": "Saved results file not found",
                })
            except (ET.ParseError, ValueError, KeyError) as exc:
                row.update({
                    "status": "invalid",
                    "error": str(exc),
                })

            rows.append(row)

    return {
        "source": "preserved SUMO tripinfo files",
        "average_scope": "completed, non-vaporized trips only",
        "limitations": [
            "Unfinished and vaporized trips are excluded from averages.",
            "Records do not include vehicles absent from the tripinfo output.",
            "Filenames alone do not verify seed, controller version, or interventions.",
            "These individual-run summaries are not matched-vehicle comparisons.",
        ],
        "results": rows,
    }