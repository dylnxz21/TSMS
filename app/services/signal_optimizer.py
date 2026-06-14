def optimize_signal_timing(north, south, east, west, cycle_time=90, all_red=5):
    ns_demand = north + south
    ew_demand = east + west

    total_demand = ns_demand + ew_demand

    available_green_time = cycle_time - all_red

    if total_demand == 0:
        return {
            "ns_green": available_green_time // 2,
            "ew_green": available_green_time // 2,
            "all_red": all_red,
            "cycle_time": cycle_time,
            "ns_demand": ns_demand,
            "ew_demand": ew_demand,
            "reason": "Traffic demand is equal or zero, green time divided equally"
        }

    ns_green = int((ns_demand / total_demand) * available_green_time)
    ew_green = available_green_time - ns_green

    min_green = 10

    if ns_green < min_green:
        ns_green = min_green
        ew_green = available_green_time - ns_green

    if ew_green < min_green:
        ew_green = min_green
        ns_green = available_green_time - ew_green

    if ns_demand > ew_demand:
        reason = "North-South demand is higher, therefore more green time is assigned to NS direction"
    elif ew_demand > ns_demand:
        reason = "East-West demand is higher, therefore more green time is assigned to EW direction"
    else:
        reason = "Traffic demand is balanced, green time is distributed equally"

    return {
        "ns_green": ns_green,
        "ew_green": ew_green,
        "all_red": all_red,
        "cycle_time": cycle_time,
        "ns_demand": ns_demand,
        "ew_demand": ew_demand,
        "reason": reason
    }