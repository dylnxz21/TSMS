import sumolib
import heapq
from sqlalchemy.orm import aliased

from app.models.incident import Incident
from app.models.intersection import Intersection
from app.models.road_connection import RoadConnection
from app.services.route_optimizer import dijkstra_route


def build_sumo_route(
    connections,
    start_id,
    destination_id,
    network_file="sumo/city.net.xml"
):
    # Calculate the route using the existing TSMS algorithm.
    result = dijkstra_route(
        connections,
        start_id,
        destination_id
    )

    intersections = result["best_route"]

    if len(intersections) < 2:
        return {
            "success": False,
            "reason": "No road route found",
            "edges": []
        }

    # Load the SUMO road network.
    network = sumolib.net.readNet(network_file)

    edges = []

    # Convert intersection pairs into SUMO edges.
    for start, end in zip(
        intersections,
        intersections[1:]
    ):
        matching_edges = [
            edge for edge in network.getEdges()
            if edge.getFromNode().getID() == start
            and edge.getToNode().getID() == end
        ]

        if not matching_edges:
            return {
                "success": False,
                "reason": (
                    f"No SUMO edge between {start} and {end}"
                ),
                "edges": []
            }

        edges.append(matching_edges[0].getID())

    # Check that consecutive edges allow the required turns.
    for current_id, next_id in zip(edges, edges[1:]):
        current_edge = network.getEdge(current_id)
        next_edge = network.getEdge(next_id)

        if next_edge not in current_edge.getOutgoing():
            return {
                "success": False,
                "reason": (
                    f"SUMO does not permit the turn "
                    f"from {current_id} to {next_id}"
                ),
                "edges": []
            }

    return {
        "success": True,
        "intersections": intersections,
        "edges": edges,
        "total_cost": result["total_cost"]
    }
from types import SimpleNamespace


def build_sumo_connections(network_file="sumo/city.net.xml"):
    network = sumolib.net.readNet(network_file)

    connections = []

    for edge in network.getEdges():
        travel_time = edge.getLength() / edge.getSpeed()

        connection = SimpleNamespace(
            from_intersection_id=edge.getFromNode().getID(),
            to_intersection_id=edge.getToNode().getID(),
            travel_time=travel_time,
            queue_length=0,
            average_delay=0
        )

        connections.append(connection)

    return connections
def build_live_sumo_connections(conn):
    """
    Build a Dijkstra-compatible road graph using
    current SUMO traffic measurements.

    Must be called while holding the SUMO lock.
    """
    connections = []

    for edge_id in conn.edge.getIDList():
        # Skip internal SUMO junction edges.
        if edge_id.startswith(":"):
            continue

        lane_id = conn.edge.getLaneNumber(edge_id)

        if lane_id == 0:
            continue

        first_lane = f"{edge_id}_0"

        length = conn.lane.getLength(first_lane)
        speed_limit = conn.lane.getMaxSpeed(first_lane)

        mean_speed = conn.edge.getLastStepMeanSpeed(edge_id)
        vehicles = conn.edge.getLastStepVehicleNumber(edge_id)
        halted = conn.edge.getLastStepHaltingNumber(edge_id)

        # Free-flow travel time.
        free_flow_time = length / max(speed_limit, 0.1)

        # Estimate congestion from observed speed.
        if vehicles > 0:
            effective_speed = max(
                min(mean_speed, speed_limit),
                0.1
            )
            travel_time = length / effective_speed
        else:
            travel_time = free_flow_time        
        # Add a congestion penalty for halted vehicles.
        congestion_penalty = halted * 5.0

        connection = SimpleNamespace(
            from_intersection_id=edge_id[:2],
            to_intersection_id=edge_id[2:],
            travel_time=travel_time,
            queue_length=congestion_penalty,
            average_delay=0
        )

        connections.append(connection)

    return connections
def build_turn_aware_route(
    connections,
    current_edge,
    destination_edge,
    network_file="sumo/city.net.xml",
    closed_edges=None
):
    closed_edges = set(closed_edges or [])

    if destination_edge in closed_edges:
        raise ValueError("The destination road is closed")
    network = sumolib.net.readNet(network_file)

    # Road IDs in this network concatenate their two node IDs.
    costs = {
        (
            str(connection.from_intersection_id)
            + str(connection.to_intersection_id)
        ): (
            connection.travel_time
            + connection.queue_length
            + connection.average_delay
        )
        for connection in connections
    }

    queue = [(0.0, current_edge, [current_edge])]
    visited = set()

    while queue:
        total_cost, edge_id, path = heapq.heappop(queue)

        if edge_id in visited:
            continue

        visited.add(edge_id)

        if edge_id == destination_edge:
            return path

        edge = network.getEdge(edge_id)

        # Explore only turns present in the SUMO network.
        for next_edge in edge.getOutgoing():
            next_id = next_edge.getID()

            if (
                next_id in visited
                or next_id not in costs
                or next_id in closed_edges
            ):
                continue

            heapq.heappush(
                queue,
                (
                    total_cost + costs[next_id],
                    next_id,
                    path + [next_id]
                )
            )

    raise ValueError(
        "No route with permitted turns reaches the destination"
    )
def get_active_sumo_incident_delays(db):
    """
    Map SUMO road IDs to additional incident delay in seconds.
    """
    origin = aliased(Intersection)
    destination = aliased(Intersection)

    rows = (
        db.query(
            origin.name,
            destination.name,
            Incident.delay_impact
        )
        .select_from(Incident)
        .join(
            RoadConnection,
            Incident.connection_id == RoadConnection.id
        )
        .join(
            origin,
            RoadConnection.from_intersection_id == origin.id
        )
        .join(
            destination,
            RoadConnection.to_intersection_id == destination.id
        )
        .filter(Incident.active.is_(True))
        .all()
    )

    delays = {}

    for from_name, to_name, delay in rows:
        edge_id = from_name + to_name

        delays[edge_id] = (
            delays.get(edge_id, 0.0)
            + float(delay or 0.0)
        )

    return delays
def get_active_sumo_incident_effects(db):
    """
    Return active incident details mapped to SUMO road IDs.
    """
    origin = aliased(Intersection)
    destination = aliased(Intersection)

    rows = (
        db.query(
            Incident.id,
            Incident.incident_type,
            Incident.severity,
            origin.name,
            destination.name
        )
        .select_from(Incident)
        .join(
            RoadConnection,
            Incident.connection_id == RoadConnection.id
        )
        .join(
            origin,
            RoadConnection.from_intersection_id == origin.id
        )
        .join(
            destination,
            RoadConnection.to_intersection_id == destination.id
        )
        .filter(Incident.active.is_(True))
        .all()
    )

    return [
        {
            "incident_id": incident_id,
            "incident_type": incident_type,
            "severity": severity,
            "edge_id": from_name + to_name
        }
        for (
            incident_id,
            incident_type,
            severity,
            from_name,
            to_name
        ) in rows
    ]
def reroute_sumo_vehicle(conn, vehicle_id, incident_delays=None, closed_edges=None):
    """
    Reroute one SUMO vehicle using the existing
    Dijkstra algorithm and live traffic measurements.

    Caller must hold the SUMO lock.
    """
    vehicle_ids = conn.vehicle.getIDList()

    if vehicle_id not in vehicle_ids:
        raise ValueError(
            f"Vehicle '{vehicle_id}' is not active"
        )

    current_edge = conn.vehicle.getRoadID(vehicle_id)
    if not current_edge:
        raise ValueError(
            "Vehicle is not currently on a road. Try again shortly."
        )
    original_route = list(conn.vehicle.getRoute(vehicle_id))
    original_route_index = conn.vehicle.getRouteIndex(vehicle_id)

    original_remaining_route = original_route[
        original_route_index:
    ]

    if current_edge.startswith(":"):
        raise ValueError(
            "Vehicle is inside a junction. Try again shortly."
        )

    if not original_route:
        raise ValueError("Vehicle has no assigned route")

    destination_edge = original_route[-1]

    if current_edge == destination_edge:
        raise ValueError(
            "Vehicle is already on its destination edge"
        )

    # Build routing costs using live traffic measurements.
    connections = build_live_sumo_connections(conn)
    incident_delays = incident_delays or {}

    for connection in connections:
        edge_id = (
            str(connection.from_intersection_id)
            + str(connection.to_intersection_id)
        )

        connection.average_delay += incident_delays.get(
            edge_id,
            0.0
        )
    edge_costs = {
        (
            str(connection.from_intersection_id)
            + str(connection.to_intersection_id)
        ): (
            connection.travel_time
            + connection.queue_length
            + connection.average_delay
        )
        for connection in connections
    }
    new_route = build_turn_aware_route(
        connections,
        current_edge,
        destination_edge,
        closed_edges=closed_edges
    )
  
    # Validate every turn, including the route boundaries.
    network = sumolib.net.readNet("sumo/city.net.xml")

    for current_id, next_id in zip(new_route, new_route[1:]):
        current = network.getEdge(current_id)
        following = network.getEdge(next_id)

        if following not in current.getOutgoing():
            raise ValueError(
                f"SUMO does not permit the turn "
                f"from {current_id} to {next_id}"
            )
    # Ask SUMO to apply the replacement route.
    conn.vehicle.setRoute(vehicle_id, new_route)

    assigned_route = list(
        conn.vehicle.getRoute(vehicle_id)
    )
    assigned_route_index = conn.vehicle.getRouteIndex(vehicle_id)

    remaining_route = assigned_route[assigned_route_index:]
    # Exclude the current road: the vehicle is already on it.
    original_cost = sum(
        edge_costs[edge_id]
        for edge_id in original_remaining_route[1:]
    )

    assigned_cost = sum(
        edge_costs[edge_id]
        for edge_id in remaining_route[1:]
    )
    return {
        "success": True,
        "vehicle_id": vehicle_id,
        "original_route": original_route,
        "optimized_route": new_route,
        "destination_preserved": (
            new_route[-1] == destination_edge
        ),
        "assigned_route": assigned_route,
        "assigned_route_index": assigned_route_index,
        "remaining_route": remaining_route,
        "original_remaining_cost": round(original_cost, 2),
        "assigned_remaining_cost": round(assigned_cost, 2),
        "estimated_cost_saving": round(
            original_cost - assigned_cost,
            2
        ),
        "route_matches_request": remaining_route == new_route,
        "original_remaining_route": original_remaining_route,
        "route_changed": remaining_route != original_remaining_route
    }