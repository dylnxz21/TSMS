from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

from app.db import SessionLocal
from app.models.intersection import Intersection
from app.models.road_connection import RoadConnection


def main():
    network_file = (
        Path(__file__).resolve().parent / "sumo" / "city.net.xml"
    )
    root = ET.parse(network_file).getroot()

    # Exclude internal junction connectors.
    edges = [
        edge
        for edge in root.findall("edge")
        if not edge.get("id", "").startswith(":")
        and edge.get("from")
        and edge.get("to")
        and edge.findall("lane")
    ]

    node_ids = {
        node_id
        for edge in edges
        for node_id in (edge.get("from"), edge.get("to"))
    }

    incoming_lanes = Counter()

    for edge in edges:
        incoming_lanes[edge.get("to")] += len(edge.findall("lane"))

        # Existing incident mapping concatenates intersection names.
        expected_id = edge.get("from") + edge.get("to")
        if edge.get("id") != expected_id:
            raise ValueError(
                f"Unsupported road mapping: {edge.get('id')}"
            )

    with SessionLocal() as db:
        try:
            nodes = {}

            # Validate existing names before creating anything.
            for name in sorted(node_ids):
                matches = (
                    db.query(Intersection)
                    .filter(Intersection.name == name)
                    .all()
                )

                if len(matches) > 1:
                    raise ValueError(
                        f"Multiple database intersections named {name}. "
                        "Resolve this ambiguity before registering roads."
                    )

                if matches:
                    nodes[name] = matches[0]

            created_nodes = 0

            for name in sorted(node_ids):
                if name in nodes:
                    continue

                node = Intersection(
                    name=name,
                    location=f"SUMO city network: {name}",
                    number_of_lanes=incoming_lanes[name],
                    description=(
                        f"SUMO junction {name}; lane count "
                        "represents incoming lanes."
                    ),
                )
                db.add(node)
                nodes[name] = node
                created_nodes += 1

            db.flush()

            existing_pairs = {
                (road.from_intersection_id, road.to_intersection_id)
                for road in db.query(RoadConnection).all()
            }

            created_roads = 0

            for edge in sorted(edges, key=lambda item: item.get("id")):
                pair = (
                    nodes[edge.get("from")].id,
                    nodes[edge.get("to")].id,
                )

                if pair in existing_pairs:
                    continue

                # Use the first lane, matching the live routing model.
                lane = edge.find("lane")
                length = float(lane.get("length"))
                speed = float(lane.get("speed"))

                if length <= 0 or speed <= 0:
                    raise ValueError(
                        f"Invalid length or speed on {edge.get('id')}"
                    )

                db.add(
                    RoadConnection(
                        from_intersection_id=pair[0],
                        to_intersection_id=pair[1],
                        distance=length,
                        travel_time=length / speed,
                        queue_length=0,
                        average_delay=0,
                    )
                )
                existing_pairs.add(pair)
                created_roads += 1

            db.commit()

            print(f"SUMO junctions found: {len(node_ids)}")
            print(f"SUMO directed roads found: {len(edges)}")
            print(f"New database intersections: {created_nodes}")
            print(f"New database road connections: {created_roads}")
            print("Existing records and IDs preserved.")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    main()