def activate_green_wave(emergency_vehicle_type, route, priority_duration):
    if not route or len(route) < 2:
        return {
            "status": "failed",
            "message": "Emergency route must contain at least two intersections",
            "green_wave_route": route,
            "affected_intersections": len(route)
        }

    return {
        "status": "activated",
        "message": (
            f"Green wave activated for {emergency_vehicle_type}. "
            f"Traffic signals along the route are prioritized for emergency passage."
        ),
        "green_wave_route": route,
        "affected_intersections": len(route),
        "priority_duration": priority_duration
    }