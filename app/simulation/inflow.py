def inflow_multiplier_at_time(t: float, events: list[dict]) -> dict:
    """
    Returns multipliers for NS and EW at time t.
    events dict format (from DB converted to dict):
      {"type": "...", "start_time": 100, "end_time": 200, "direction": "NS", "intensity": 3}
    """
    mult = {"NS": 1.0, "EW": 1.0}
    for e in events:
        if e["start_time"] <= t < e["end_time"]:
            d = e["direction"]
            mult[d] *= float(e.get("intensity", 2))
    return mult

def effective_rate(baseline_inflow: dict, t: float, events: list[dict]) -> float:
    ns_base = float(baseline_inflow.get("north", 0)) + float(baseline_inflow.get("south", 0))
    ew_base = float(baseline_inflow.get("east", 0)) + float(baseline_inflow.get("west", 0))

    mult = inflow_multiplier_at_time(t, events)
    ns = ns_base * mult["NS"]
    ew = ew_base * mult["EW"]
    return ns + ew