import heapq

def dijkstra_route(connections, start_id, destination_id):
    graph = {}

    for conn in connections:
        cost = conn.travel_time + conn.queue_length + conn.average_delay

        if conn.from_intersection_id not in graph:
            graph[conn.from_intersection_id] = []

        graph[conn.from_intersection_id].append(
            (conn.to_intersection_id, cost)
        )

    queue = [(0, start_id, [])]
    visited = set()

    while queue:
        total_cost, current, path = heapq.heappop(queue)

        if current in visited:
            continue

        visited.add(current)
        path = path + [current]

        if current == destination_id:
            return {
                "best_route": path,
                "total_cost": round(total_cost, 2)
            }

        for neighbor, cost in graph.get(current, []):
            if neighbor not in visited:
                heapq.heappush(
                    queue,
                    (total_cost + cost, neighbor, path)
                )

    return {
        "best_route": [],
        "total_cost": None,
        "message": "No route found"
    }