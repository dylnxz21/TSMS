
from app.services.sumo_service import (
    _calculate_adaptive_green_times_v3
)

test_cases = [
    {
        "phase_0_waiting": 0,
        "phase_2_waiting": 0,
        "phase_0_vehicles": 0,
        "phase_2_vehicles": 0
    },
    {
        "phase_0_waiting": 4,
        "phase_2_waiting": 1,
        "phase_0_vehicles": 7,
        "phase_2_vehicles": 5
    },
    {
        "phase_0_waiting": 1,
        "phase_2_waiting": 5,
        "phase_0_vehicles": 3,
        "phase_2_vehicles": 8
    },
    {
        "phase_0_waiting": 2,
        "phase_2_waiting": 2,
        "phase_0_vehicles": 5,
        "phase_2_vehicles": 5
    }
]

for i, traffic in enumerate(test_cases, start=1):
    result = _calculate_adaptive_green_times_v3(traffic)

    assert result["green_0"] + result["green_2"] == 80
    assert 30 <= result["green_0"] <= 50
    assert 30 <= result["green_2"] <= 50

    print(f"Test {i}: {result}")

print("All V3 tests passed.")
