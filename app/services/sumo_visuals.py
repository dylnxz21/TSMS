"""Display-only signal markers for the active SUMO connection."""

_connection = None
_markers = []
_failed = False


def update_signal_markers(conn):
    global _connection, _markers, _failed

    if conn is not _connection:
        _connection = conn
        _markers = []
        _failed = False

    if _failed:
        return

    try:
        if not _markers:
            _create_markers(conn)

        states = {
            tls_id: conn.trafficlight.getRedYellowGreenState(tls_id)
            for tls_id in {item[0] for item in _markers}
        }

        colors = {
            "r": (240, 45, 45, 255),
            "u": (255, 130, 25, 255),
            "y": (255, 210, 20, 255),
            "G": (30, 230, 85, 255),
            "g": (100, 190, 110, 255),
            "s": (180, 100, 220, 255),
            "o": (170, 130, 50, 255),
            "O": (110, 110, 110, 255),
        }

        for tls_id, index, marker_id in _markers:
            state = states[tls_id]
            symbol = state[index] if index < len(state) else "O"
            conn.poi.setColor(
                marker_id,
                colors.get(symbol, (110, 110, 110, 255))
            )

    except Exception as exc:
        # A display failure must not stop the simulation.
        _failed = True
        print(f"SUMO signal markers disabled: {exc}")


def _create_markers(conn):
    existing = set(conn.poi.getIDList())

    for tls_id in conn.trafficlight.getIDList():
        links = conn.trafficlight.getControlledLinks(tls_id)
        lane_slots = {}

        for index, group in enumerate(links):
            incoming_lanes = sorted({link[0] for link in group})

            for lane_id in incoming_lanes:
                shape = conn.lane.getShape(lane_id)

                if len(shape) < 2:
                    continue

                # Find the final non-zero segment of the lane.
                end_x, end_y = shape[-1]
                direction = None

                for start_x, start_y in reversed(shape[:-1]):
                    dx = end_x - start_x
                    dy = end_y - start_y
                    length = (dx * dx + dy * dy) ** 0.5

                    if length > 0.001:
                        direction = (dx / length, dy / length)
                        break

                if direction is None:
                    continue

                ux, uy = direction
                slot = lane_slots.get(lane_id, 0)
                lane_slots[lane_id] = slot + 1

                # Stack movement markers beside the incoming lane.
                upstream = 8.0 + slot * 5.0
                side = conn.lane.getWidth(lane_id) / 2.0 + 5.0

                x = end_x - ux * upstream + uy * side
                y = end_y - uy * upstream - ux * side

                marker_id = (
                    f"tsms_signal_visual:{tls_id}:{index}:{lane_id}"
                )

                if marker_id not in existing:
                    conn.poi.add(
                        marker_id,
                        x,
                        y,
                        (110, 110, 110, 255),
                        poiType="tsms_signal_visual",
                        layer=100,
                        width=4.0,
                        height=4.0,
                    )
                    existing.add(marker_id)

                _markers.append((tls_id, index, marker_id))