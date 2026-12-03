
from pathlib import Path
import copy
import xml.etree.ElementTree as ET

SUMO_DIR = Path("sumo")
SOURCE = SUMO_DIR / "city.rou.xml"

tree = ET.parse(SOURCE)
root = tree.getroot()

original_vehicles = root.findall("vehicle")
original_count = len(original_vehicles)

print(f"Original vehicles: {original_count}")

if original_count != 300:
    raise ValueError("Expected 300 original vehicles")

scenarios = {
    "low": 150,
    "medium": 300,
    "high": 450
}

for name, count in scenarios.items():

    new_root = copy.deepcopy(root)

    # Remove original vehicle definitions.
    for vehicle in list(new_root.findall("vehicle")):
        new_root.remove(vehicle)

    for i in range(count):

        # Reuse the original vehicle routes and attributes.
        source_index = i % original_count

        vehicle = copy.deepcopy(
            original_vehicles[source_index]
        )

        # Assign a unique vehicle ID.
        vehicle.set("id", str(i))

        # Spread departures across 600 seconds.
        departure_time = i * 600 / count
        vehicle.set("depart", f"{departure_time:.2f}")

        new_root.append(vehicle)

    output = SUMO_DIR / f"city_{name}.rou.xml"

    new_tree = ET.ElementTree(new_root)

    ET.indent(new_tree, space="    ")

    new_tree.write(
        output,
        encoding="utf-8",
        xml_declaration=True
    )

    print(f"{name.upper()}: {count} vehicles -> {output}")

print("All traffic scenarios generated.")
