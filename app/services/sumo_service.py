
from pathlib import Path
import subprocess
import sys

import traci
import sumolib
from app.db import get_db

from app.services.sumo_routing import get_active_sumo_incident_effects
from app.services.sumo_visuals import update_signal_markers
from app.services.sumo_routing import (
    reroute_sumo_vehicle,
    get_active_sumo_incident_delays
)

# Location of the SUMO simulation files
BASE_DIR = Path(__file__).resolve().parents[2]
SUMO_CONFIG = BASE_DIR / "sumo" / "city.sumocfg"
_sumo_adaptive_enabled = False
_sumo_controller_version = "v2"
_sumo_adaptive_last_update = -30
# Signals temporarily controlled by emergency priority.
# Access only while holding _sumo_lock.
_sumo_emergency_reservations = {}
_sumo_emergency_results = {}
_sumo_auto_priority_enabled = False
_sumo_auto_priority_events = {}
_sumo_adaptive_latest = None
_sumo_mode = "fixed"

# Green-light updates waiting for the next cycle.
_sumo_v3_pending_updates = {}

def run_sumo_simulation(duration=60):

    if not SUMO_CONFIG.exists():
        raise FileNotFoundError(
            f"SUMO configuration not found: {SUMO_CONFIG}"
        )

    # Find the installed SUMO executable
    sumo_binary = sumolib.checkBinary("sumo")

    # Start the SUMO simulation
    traci.start([
        sumo_binary,
        "-c", str(SUMO_CONFIG),
        "--start"
    ])

    simulation_log = []
    total_arrived = 0

    try:
        for step in range(duration):

            # Advance SUMO by one simulation step
            traci.simulationStep()

            # Get vehicles currently on the roads
            vehicle_ids = traci.vehicle.getIDList()

            # Count nearly stopped vehicles
            waiting_vehicles = sum(
                1
                for vehicle_id in vehicle_ids
                if traci.vehicle.getSpeed(vehicle_id) < 0.1
            )

            # Vehicles reaching their destinations this step
            arrived_this_step = (
                traci.simulation.getArrivedNumber()
            )

            total_arrived += arrived_this_step

            simulation_log.append({
                "time": traci.simulation.getTime(),
                "vehicles_on_road": len(vehicle_ids),
                "waiting_vehicles": waiting_vehicles,
                "arrived_this_step": arrived_this_step,
                "total_arrived": total_arrived
            })

    finally:
        # Close the connection even if an error occurs
        traci.close()

    return {
        "status": "completed",
        "duration": duration,
        "total_arrived": total_arrived,
        "simulation_log": simulation_log
    }


import threading
import time

_sumo_lock = threading.RLock()
_sumo_connection = None
_sumo_state = "stopped"
_sumo_arrived = 0
_sumo_thread = None
_sumo_latest = {}
_sumo_error = None
_sumo_commands = []
_sumo_command_results = {}
_sumo_next_command_id = 0

SIMULATION_END = 600
STEP_DELAY = 0.2

# ======================================================
# SUMO PERFORMANCE METRICS
# ======================================================

_sumo_performance = {
    "total_waiting_time": 0.0,
    "total_time_loss": 0.0,
    "queue_sum": 0,
    "samples": 0,
    "total_arrived": 0
}


def _collect_performance_metrics(conn):
    """
    Collect sampled network metrics once per simulation step.
    Caller holds the SUMO lock.
    """
    global _sumo_performance

    vehicle_ids = conn.vehicle.getIDList()
    step_seconds = conn.simulation.getDeltaT()

    stopped_count = 0
    active_vehicle_time_loss = 0.0

    for vehicle_id in vehicle_ids:
        if conn.vehicle.getSpeed(vehicle_id) < 0.1:
            stopped_count += 1

        active_vehicle_time_loss += (
            conn.vehicle.getTimeLoss(vehicle_id)
        )

    stopped_vehicle_seconds = stopped_count * step_seconds

    _sumo_performance["queue_sum"] += stopped_vehicle_seconds
    _sumo_performance["total_waiting_time"] += (
        stopped_vehicle_seconds
    )

    _sumo_performance["samples"] += 1
    _sumo_performance["sampled_seconds"] = (
        _sumo_performance.get("sampled_seconds", 0.0)
        + step_seconds
    )

    _sumo_performance["total_arrived"] += (
        conn.simulation.getArrivedNumber()
    )

    # Snapshot, not an accumulated sum across simulation steps.
    _sumo_performance["total_time_loss"] = active_vehicle_time_loss


def _get_snapshot(conn):
    global _sumo_arrived

    vehicles = conn.vehicle.getIDList()

    waiting = sum(
        conn.vehicle.getSpeed(vehicle_id) < 0.1
        for vehicle_id in vehicles
    )

    _sumo_arrived += conn.simulation.getArrivedNumber()

    snapshot = {
        "time": conn.simulation.getTime(),
        "vehicles_on_road": len(vehicles),
        "waiting_vehicles": waiting,
        "total_arrived": _sumo_arrived
    }

    # Collect congestion measurements for B1.
    snapshot["intersection_traffic"] = (
        _get_intersection_traffic(conn, "B1")
    )

    return snapshot
def _get_intersection_traffic(conn, traffic_light_id):
    """
    Measure vehicles waiting on incoming lanes
    controlled by a SUMO traffic light.

    Must be called from the SUMO worker thread.
    """

    if traffic_light_id not in conn.trafficlight.getIDList():
        raise ValueError(
            f"Traffic light '{traffic_light_id}' does not exist"
        )

    controlled_links = conn.trafficlight.getControlledLinks(
        traffic_light_id
    )

    signal_state = conn.trafficlight.getRedYellowGreenState(
        traffic_light_id
    )

    incoming_lanes = set()
    phase_0_lanes = set()
    phase_2_lanes = set()

    program_id = conn.trafficlight.getProgram(
        traffic_light_id
    )

    programs = conn.trafficlight.getAllProgramLogics(
        traffic_light_id
    )

    program = next(
        (p for p in programs if p.programID == program_id),
        None
    )

    if program is None or len(program.phases) != 4:
        raise ValueError("Expected a four-phase traffic program")

    for index, links in enumerate(controlled_links):
        if not links:
            continue

        for link in links:
            incoming_lane = link[0]
            incoming_lanes.add(incoming_lane)

            if program.phases[0].state[index] in ("G", "g"):
                phase_0_lanes.add(incoming_lane)

            if program.phases[2].state[index] in ("G", "g"):
                phase_2_lanes.add(incoming_lane)

    def count_waiting(lanes):
        return sum(
            conn.lane.getLastStepHaltingNumber(lane)
            for lane in lanes
        )
    def count_vehicles(lanes):
        return sum(
            conn.lane.getLastStepVehicleNumber(lane)
            for lane in lanes
        )
    # Diagnostic: inspect lane coverage and vehicle demand.
    all_lanes = incoming_lanes

    unassigned_lanes = (
        all_lanes - phase_0_lanes - phase_2_lanes
    )

    overlapping_lanes = (
        phase_0_lanes & phase_2_lanes
    )

    total_vehicles = sum(
        conn.lane.getLastStepVehicleNumber(lane)
        for lane in all_lanes
    )

    print(
        f"[TRAFFIC DEBUG] {traffic_light_id}: "
        f"lanes={len(all_lanes)}, "
        f"phase0_lanes={len(phase_0_lanes)}, "
        f"phase2_lanes={len(phase_2_lanes)}, "
        f"unassigned={len(unassigned_lanes)}, "
        f"overlap={len(overlapping_lanes)}, "
        f"vehicles={total_vehicles}, "
        f"halted={count_waiting(all_lanes)}",
        flush=True
    )
    return {
        "intersection": traffic_light_id,

        "current_phase": conn.trafficlight.getPhase(
            traffic_light_id
        ),

        "current_state": signal_state,

        "total_waiting": count_waiting(incoming_lanes),

        "phase_0_waiting": count_waiting(phase_0_lanes),
        "phase_2_waiting": count_waiting(phase_2_lanes),

        "phase_0_vehicles": count_vehicles(phase_0_lanes),
        "phase_2_vehicles": count_vehicles(phase_2_lanes),

        "total_vehicles": count_vehicles(incoming_lanes)
    }

def _calculate_adaptive_green_times(traffic):
    """
    Adaptive traffic-light control V2.

    Distributes green time according to waiting vehicles,
    while maintaining balanced green durations.
    """

    waiting_0 = traffic["phase_0_waiting"]
    waiting_2 = traffic["phase_2_waiting"]

    total_green = 80
    minimum_green = 30
    maximum_green = 50

    # Add baseline demand to both directions.
    demand_0 = waiting_0 + 1
    demand_2 = waiting_2 + 1

    total_demand = demand_0 + demand_2

    # Allocate green time proportionally.
    green_0 = round(
        total_green * demand_0 / total_demand
    )

    # Restrict extreme allocations.
    green_0 = max(
        minimum_green,
        min(maximum_green, green_0)
    )

    # Preserve the total green duration.
    green_2 = total_green - green_0

    return {
        "green_0": green_0,
        "green_2": green_2
    }



def _calculate_adaptive_green_times_v3(traffic):
    """
    Adaptive V3: weighted traffic-demand controller.

    Considers both stopped and moving vehicles.
    Preserves the 80-second green-time budget.
    """

    waiting_0 = traffic["phase_0_waiting"]
    waiting_2 = traffic["phase_2_waiting"]

    vehicles_0 = traffic["phase_0_vehicles"]
    vehicles_2 = traffic["phase_2_vehicles"]

    # Moving vehicles = total vehicles - stopped vehicles.
    moving_0 = max(0, vehicles_0 - waiting_0)
    moving_2 = max(0, vehicles_2 - waiting_2)

    # Give stopped vehicles twice the weight.
    demand_0 = (2 * waiting_0) + moving_0
    demand_2 = (2 * waiting_2) + moving_2

    total_green = 80
    minimum_green = 30
    maximum_green = 50

    # Keep balanced timings when demand is similar.
    if abs(demand_0 - demand_2) <= 2:
        return {
            "green_0": 40,
            "green_2": 40
        }

    # Add 1 to avoid division by zero.
    adjusted_0 = demand_0 + 1
    adjusted_2 = demand_2 + 1

    total_demand = adjusted_0 + adjusted_2

    green_0 = round(
        total_green * adjusted_0 / total_demand
    )

    green_0 = max(
        minimum_green,
        min(maximum_green, green_0)
    )

    green_2 = total_green - green_0

    return {
        "green_0": green_0,
        "green_2": green_2
    }


def _run_adaptive_control(conn):
    """
    Adaptive V2:
        Apply calculated green times immediately.

    Adaptive V3:
        Calculate green times every 30 seconds,
        but store them until a cycle boundary.

    Runs inside the SUMO worker thread.
    Caller must hold _sumo_lock.
    """

    global _sumo_adaptive_last_update
    global _sumo_adaptive_latest
    global _sumo_v3_pending_updates

    simulation_time = conn.simulation.getTime()

    # Recalculate every 30 simulation seconds.
    if simulation_time - _sumo_adaptive_last_update < 30:
        return

    adaptive_intersections = [
        "A1", "B0", "B1", "B2", "C1"
    ]

    decisions = {}

    for intersection_id in adaptive_intersections:
        if intersection_id in _sumo_emergency_reservations:
            decisions[intersection_id] = {
                "intersection": intersection_id,
                "simulation_time": simulation_time,
                "status": "emergency_priority",
                "verified": False
            }
            continue


        traffic = _get_intersection_traffic(
            conn,
            intersection_id
        )

        if _sumo_controller_version == "v3":

            timings = _calculate_adaptive_green_times_v3(
                traffic
            )

            # Store the latest proposed timings.
            # Do not modify SUMO's signal program yet.
            _sumo_v3_pending_updates[intersection_id] = {
                "green_0": timings["green_0"],
                "green_2": timings["green_2"],
                "calculated_at": simulation_time
            }

            print(
                f"[V3 PENDING] {intersection_id}: "
                f"green=({timings['green_0']}, "
                f"{timings['green_2']}), "
                f"time={simulation_time}",
                flush=True
            )

            # Pending does not mean applied or verified.
            decisions[intersection_id] = {
                "intersection": intersection_id,
                "simulation_time": simulation_time,
                "phase_0_waiting": traffic["phase_0_waiting"],
                "phase_2_waiting": traffic["phase_2_waiting"],
                "green_0": timings["green_0"],
                "green_2": timings["green_2"],
                "actual_green_0": None,
                "actual_green_2": None,
                "verified": False,
                "status": "pending"
            }

            continue

        # Existing Adaptive V2 behavior.
        timings = _calculate_adaptive_green_times(
            traffic
        )

        command_id = max(
            [0]
            + list(_sumo_command_results.keys())
            + [
                command["id"]
                for command in _sumo_commands
            ]
        ) + 1

        _sumo_commands.append({
            "id": command_id,
            "intersection": intersection_id,
            "green_0": timings["green_0"],
            "green_2": timings["green_2"]
        })

        _process_sumo_commands()

        result = _sumo_command_results.get(command_id)

        if result is None or result["status"] != "applied":
            raise RuntimeError(
                f"Adaptive update failed at "
                f"{intersection_id}: {result}"
            )

        active_program_id = conn.trafficlight.getProgram(
            intersection_id
        )

        active_program = next(
            p for p in conn.trafficlight.getAllProgramLogics(
                intersection_id
            )
            if p.programID == active_program_id
        )

        actual_green_0 = active_program.phases[0].duration
        actual_green_2 = active_program.phases[2].duration

        verified = (
            abs(actual_green_0 - timings["green_0"]) < 0.001
            and abs(actual_green_2 - timings["green_2"]) < 0.001
        )

        decisions[intersection_id] = {
            "intersection": intersection_id,
            "simulation_time": simulation_time,
            "phase_0_waiting": traffic["phase_0_waiting"],
            "phase_2_waiting": traffic["phase_2_waiting"],
            "green_0": timings["green_0"],
            "green_2": timings["green_2"],
            "actual_green_0": actual_green_0,
            "actual_green_2": actual_green_2,
            "verified": verified
        }

    _sumo_adaptive_latest = decisions
    _sumo_adaptive_last_update = simulation_time

def _process_sumo_commands():
    """
    Runs only inside the SUMO simulation worker thread.
    The caller must hold _sumo_lock.
    """
    import copy

    # Process only commands present at the beginning of this call.
    for _ in range(len(_sumo_commands)):
        command = _sumo_commands.pop(0)
        command_id = command["id"]
        traffic_light_id = command["intersection"]
        if traffic_light_id in _sumo_emergency_reservations:
            _sumo_commands.append(command)
            continue
        

        try:
            conn = _sumo_connection

            if traffic_light_id not in conn.trafficlight.getIDList():
                raise ValueError(
                    f"Traffic light '{traffic_light_id}' does not exist"
                )

            active_program = conn.trafficlight.getProgram(
                traffic_light_id
            )

            programs = conn.trafficlight.getAllProgramLogics(
                traffic_light_id
            )

            program = next(
                (
                    p for p in programs
                    if p.programID == active_program
                ),
                None
            )

            if program is None:
                raise ValueError("Active signal program not found")

            if len(program.phases) != 4:
                raise ValueError(
                    "This fixed-plan controller requires four phases"
                )

            states = [phase.state for phase in program.phases]

            if not (
                "G" in states[0]
                and "y" in states[1]
                and "G" in states[2]
                and "y" in states[3]
            ):
                raise ValueError("Unexpected signal phase configuration")

            
            # Record the current phase before changing the program.
            phase_before = conn.trafficlight.getPhase(
                traffic_light_id
            )

            next_switch_before = conn.trafficlight.getNextSwitch(
                traffic_light_id
            )

            # Copy the existing program.
            new_program = copy.deepcopy(program)

            new_program.phases[0].duration = command["green_0"]
            new_program.phases[2].duration = command["green_2"]

            # Apply the updated signal program.
            conn.trafficlight.setProgramLogic(
                traffic_light_id,
                new_program
            )

            # Check the phase after applying the update.
            phase_after = conn.trafficlight.getPhase(
                traffic_light_id
            )

            next_switch_after = conn.trafficlight.getNextSwitch(
            traffic_light_id
            )

            print(
                f"[SUMO PHASE CHECK] {traffic_light_id}: "
                f"phase={phase_before}->{phase_after}, "
                f"next_switch={next_switch_before}->{next_switch_after}",
                flush=True
            )
            

            # Read back the active program from SUMO.
            active_id = conn.trafficlight.getProgram(traffic_light_id)

            updated_program = next(
                p for p in conn.trafficlight.getAllProgramLogics(
                    traffic_light_id
                )
                if p.programID == active_id
            )

            actual_green_0 = updated_program.phases[0].duration
            actual_green_2 = updated_program.phases[2].duration

            print(
                f"[SUMO VERIFY] {traffic_light_id}: "
                f"requested=({command['green_0']}, {command['green_2']}), "
                f"actual=({actual_green_0}, {actual_green_2})",
                flush=True
            )

            if (
                actual_green_0 != command["green_0"]
                or actual_green_2 != command["green_2"]
            ):
                raise RuntimeError(
                    "SUMO did not retain the requested phase durations"
                )

            _sumo_command_results[command_id] = {
                "command_id": command_id,
                "status": "applied",
                "intersection": traffic_light_id,
                "green_phase_0": command["green_0"],
                "green_phase_2": command["green_2"]
            }

        except Exception as exc:
            _sumo_command_results[command_id] = {
                "command_id": command_id,
                "status": "failed",
                "intersection": traffic_light_id,
                "error": str(exc)
            }
def _apply_sumo_accident_effects(
    conn,
    incidents,
    original_speeds
):
    """
    Apply accident speed reductions and restore cleared roads.

    Caller must hold the SUMO lock.
    original_speeds belongs to the current simulation worker.
    """
    affected_edges = {}

    for incident in incidents:
        if incident["incident_type"].strip().lower() != "accident":
            continue

        edge_id = incident["edge_id"]
        severity = int(incident["severity"])

        if not 1 <= severity <= 5:
            raise ValueError(
                f"Invalid severity for incident "
                f"{incident['incident_id']}"
            )

        # Multiple accidents on one road use the highest severity.
        affected_edges[edge_id] = max(
            affected_edges.get(edge_id, 0),
            severity
        )

    desired_speeds = {}

    for edge_id, severity in affected_edges.items():
        # Modelling rule: severity 1–5 retains 85%–25% of speed.
        factor = 1.0 - 0.15 * severity

        for lane_index in range(conn.edge.getLaneNumber(edge_id)):
            lane_id = f"{edge_id}_{lane_index}"

            if lane_id not in original_speeds:
                original_speeds[lane_id] = conn.lane.getMaxSpeed(
                    lane_id
                )

            desired_speeds[lane_id] = (
                original_speeds[lane_id] * factor
            )

    # Restore lanes with no remaining active accident.
    for lane_id in list(original_speeds):
        if lane_id not in desired_speeds:
            conn.lane.setMaxSpeed(
                lane_id,
                original_speeds[lane_id]
            )
            del original_speeds[lane_id]

    for lane_id, speed in desired_speeds.items():
        conn.lane.setMaxSpeed(lane_id, speed)

def _apply_sumo_closure_effects(
    conn,
    incidents,
    original_permissions
):
    """
    Block closed roads and restore their original permissions.

    Caller must hold the SUMO lock.
    """
    closed_edges = {
        incident["edge_id"]
        for incident in incidents
        if incident["incident_type"].strip().lower()
        == "road_closure"
    }

    closed_lanes = set()

    for edge_id in closed_edges:
        for index in range(conn.edge.getLaneNumber(edge_id)):
            lane_id = f"{edge_id}_{index}"
            closed_lanes.add(lane_id)

            if lane_id not in original_permissions:
                original_permissions[lane_id] = list(
                    conn.lane.getDisallowed(lane_id)
                )

            conn.lane.setDisallowed(lane_id, ["all"])

    # Restore lanes only after all closures affecting them end.
    for lane_id in list(original_permissions):
        if lane_id not in closed_lanes:
            conn.lane.setDisallowed(
                lane_id,
                original_permissions[lane_id]
            )
            del original_permissions[lane_id]
def _find_sumo_priority_phase(
    conn,
    traffic_light_id,
    incoming_edge,
    outgoing_edge
):
    """
    Find a protected green for a specific road movement.

    Read-only. Caller must hold the SUMO lock.
    """
    controlled_links = conn.trafficlight.getControlledLinks(
        traffic_light_id
    )

    signal_indices = set()

    for signal_index, links in enumerate(controlled_links):
        for incoming_lane, outgoing_lane, via_lane in links:
            if (
                conn.lane.getEdgeID(incoming_lane) == incoming_edge
                and conn.lane.getEdgeID(outgoing_lane) == outgoing_edge
            ):
                signal_indices.add(signal_index)

    if not signal_indices:
        raise ValueError(
            f"No controlled movement from {incoming_edge} "
            f"to {outgoing_edge} at {traffic_light_id}"
        )

    program_id = conn.trafficlight.getProgram(traffic_light_id)

    program = next(
        (
            logic
            for logic in conn.trafficlight.getAllProgramLogics(
                traffic_light_id
            )
            if logic.programID == program_id
        ),
        None
    )

    if program is None:
        raise ValueError("Active signal program not found")

    for phase_index, phase in enumerate(program.phases):
        protected_indices = [
            index
            for index in sorted(signal_indices)
            if index < len(phase.state)
            and phase.state[index] == "G"
        ]

        if protected_indices:
            return {
                "traffic_light_id": traffic_light_id,
                "program_id": program_id,
                "phase_index": phase_index,
                "signal_indices": protected_indices,
                "phase_state": phase.state
            }

    raise ValueError(
        "This movement has no protected green in the active program"
    )
def _prepare_sumo_early_green(conn, tls_id, request, phase):
    """
    Shorten a competing green without skipping its yellow phase.
    Caller holds the SUMO lock.
    """
    target = request["phase_index"]

    if phase not in (0, 2) or phase == target:
        return

    if "early_green_adjusted_at" in request:
        return

    program = next(
        logic
        for logic in conn.trafficlight.getAllProgramLogics(tls_id)
        if logic.programID == request["program_id"]
    )

    yellow_index = (phase + 1) % 4
    expected_target = (phase + 2) % 4

    if expected_target != target:
        raise ValueError("Unsupported early-green phase sequence")

    # Empty 'next' means the normal sequential phase order.
    for index, expected_next in (
        (phase, yellow_index),
        (yellow_index, target)
    ):
        successors = tuple(program.phases[index].next)

        if successors and successors != (expected_next,):
            raise ValueError(
                "Early green requires sequential phase transitions"
            )

    now = conn.simulation.getTime()
    elapsed = conn.trafficlight.getSpentDuration(tls_id)
    remaining = max(
        0.0,
        conn.trafficlight.getNextSwitch(tls_id) - now
    )

    minimum_green = 10.0
    new_remaining = max(0.1, minimum_green - elapsed)

    # Only shorten: never extend the competing green.
    if new_remaining < remaining:
        conn.trafficlight.setPhaseDuration(
            tls_id,
            new_remaining
        )

        request.update({
            "early_green_adjusted_at": now,
            "competing_phase": phase,
            "competing_green_elapsed": elapsed,
            "minimum_green_seconds": minimum_green,
            "competing_remaining_before": remaining,
            "competing_remaining_after": (
                conn.trafficlight.getNextSwitch(tls_id) - now
            ),
            "yellow_duration_seconds": (
                program.phases[yellow_index].duration
            )
        })
def _recover_sumo_priority_after_passage(conn, tls_id, request):
    """
    Remove unused extension after confirmed vehicle passage.
    Caller holds the SUMO lock.
    """
    vehicle_id = request.get("vehicle_id")

    if not vehicle_id or request.get("passage_recovery_checked"):
        return

    cleared = False

    if vehicle_id in conn.vehicle.getIDList():
        current_edge = conn.vehicle.getRoadID(vehicle_id)

        if current_edge == request["outgoing_edge"]:
            cleared = (
                conn.vehicle.getLanePosition(vehicle_id)
                >= conn.vehicle.getLength(vehicle_id) + 2.0
            )

    elif vehicle_id in conn.simulation.getArrivedIDList():
        cleared = True

    if not cleared:
        return

    now = conn.simulation.getTime()

    # Retain the green's original scheduled end.
    original_green_end = (
        request["green_started_at"]
        + request["remaining_before_extension"]
    )

    remaining = max(
        0.0,
        conn.trafficlight.getNextSwitch(tls_id) - now
    )

    elapsed = conn.trafficlight.getSpentDuration(tls_id)

    # Keep the original green, a 10-second minimum,
    # and a 2-second recovery buffer after confirmed passage.
    desired_remaining = max(
        original_green_end - now,
        10.0 - elapsed,
        2.0
    )

    request.update({
        "vehicle_cleared_at": now,
        "passage_recovery_checked": True,
        "extension_removed_seconds": 0.0
    })

    if desired_remaining < remaining:
        previous_end = conn.trafficlight.getNextSwitch(tls_id)

        conn.trafficlight.setPhaseDuration(
            tls_id,
            desired_remaining
        )

        revised_end = conn.trafficlight.getNextSwitch(tls_id)

        request.update({
            "scheduled_green_end_before_recovery": previous_end,
            "scheduled_green_end": revised_end,
            "extension_removed_seconds": previous_end - revised_end
        })

def _update_sumo_emergency_priority(conn):
    """
    Worker only; caller holds _sumo_lock.
    Downstream reservations wait for a suitable arrival window.
    """
    now = conn.simulation.getTime()
    active_vehicle_ids = set(conn.vehicle.getIDList())

    for tls_id, request in list(
        _sumo_emergency_reservations.items()
    ):
        finished = False

        try:
            if (
                conn.trafficlight.getProgram(tls_id)
                != request["program_id"]
            ):
                raise ValueError(
                    "Signal program changed during priority"
                )

            phase = conn.trafficlight.getPhase(tls_id)

            if request["status"] == "waiting_green":
                vehicle_id = request.get("vehicle_id")
                downstream_ready = True

                if vehicle_id is not None:
                    if vehicle_id not in active_vehicle_ids:
                        raise ValueError(
                            "Vehicle left before priority started"
                        )

                    if request.get("downstream", False):
                        movements = _map_sumo_upcoming_movements(
                            conn, vehicle_id
                        )

                        matched = next(
                            (
                                item for item in movements
                                if item["traffic_light_id"] == tls_id
                                and item["incoming_edge"]
                                == request["incoming_edge"]
                                and item["outgoing_edge"]
                                == request["outgoing_edge"]
                                and item["signal_index"]
                                in request["signal_indices"]
                            ),
                            None
                        )

                        if matched is None:
                            raise ValueError(
                                "Downstream movement is no longer "
                                "on the vehicle's upcoming route"
                            )

                        if (
                            not _sumo_auto_priority_enabled
                            or not _sumo_auto_priority_coordinated
                        ):
                            request["status"] = "cancelled"
                            request["reason"] = (
                                "Automatic coordination disabled"
                            )
                            finished = True
                        else:
                            speed = conn.vehicle.getSpeed(vehicle_id)

                            # Avoid using very low acceleration speeds
                            # to schedule a downstream signal.
                            eta_seconds = (
                                matched["distance_m"] / speed
                                if speed >= 5.0 else None
                            )

                            # If another signal is still ahead first,
                            # only act while its mapped movement has
                            # protected green.
                            upstream_ready = True

                            for item in movements:
                                if item is matched:
                                    break

                                if (
                                    conn.trafficlight.getPhase(
                                        item["traffic_light_id"]
                                    )
                                    != item["phase_index"]
                                ):
                                    upstream_ready = False
                                    break

                            downstream_ready = (
                                upstream_ready
                                and eta_seconds is not None
                                and eta_seconds <= 20.0
                            )

                            request.update({
                                "arrival_estimate_updated_at": now,
                                "estimated_arrival_time": (
                                    now + eta_seconds
                                    if eta_seconds is not None else None
                                ),
                                "upstream_ready": upstream_ready,
                                "activation_window_seconds": 20.0,
                                "activation_ready": downstream_ready,
                            })

                    else:
                        upcoming = conn.vehicle.getNextTLS(vehicle_id)

                        if not (
                            upcoming
                            and upcoming[0][0] == tls_id
                            and upcoming[0][1]
                            in request["signal_indices"]
                            and upcoming[0][2] >= 0
                        ):
                            raise ValueError(
                                "Vehicle is no longer approaching "
                                "this movement"
                            )

                if not finished:
                    if now > request["deadline"]:
                        raise ValueError(
                            "Timed out waiting for the requested green"
                        )

                    if downstream_ready:
                        if request.get("downstream", False):
                            request.setdefault(
                                "coordination_activated_at", now
                            )

                        if request.get("early_green", False):
                            _prepare_sumo_early_green(
                                conn, tls_id, request, phase
                            )

                        if phase == request["phase_index"]:
                            remaining = max(
                                0.0,
                                conn.trafficlight.getNextSwitch(tls_id)
                                - now
                            )

                            conn.trafficlight.setPhaseDuration(
                                tls_id,
                                remaining + request["priority_duration"]
                            )

                            request.update({
                                "status": "holding_green",
                                "green_started_at": now,
                                "remaining_before_extension": remaining,
                                "scheduled_green_end": (
                                    conn.trafficlight.getNextSwitch(tls_id)
                                )
                            })

            elif request["status"] == "holding_green":
                if phase != request["phase_index"]:
                    request["status"] = "completed"
                    finished = True
                else:
                    _recover_sumo_priority_after_passage(
                        conn, tls_id, request
                    )

        except Exception as exc:
            request["status"] = "failed"
            request["error"] = str(exc)
            finished = True

        if finished:
            request["released_at"] = now
            _sumo_emergency_results[tls_id] = dict(request)
            del _sumo_emergency_reservations[tls_id]
            _sumo_previous_phases.pop(tls_id, None) 

def _request_automatic_sumo_priority(conn):
    """Worker only; caller holds the SUMO RLock."""
    if not _sumo_auto_priority_enabled:
        return

    for vehicle_id in conn.vehicle.getIDList():
        if conn.vehicle.getVehicleClass(vehicle_id) != "emergency":
            continue

        incoming = conn.vehicle.getRoadID(vehicle_id)

        if not incoming or incoming.startswith(":"):
            continue

        route = list(conn.vehicle.getRoute(vehicle_id))
        index = conn.vehicle.getRouteIndex(vehicle_id)

        if index < 0 or index + 1 >= len(route):
            continue

        upcoming = conn.vehicle.getNextTLS(vehicle_id)

        if not upcoming:
            continue

        tls_id, link_index, distance, state = upcoming[0]

        if distance < 0 or distance > 200:
            continue

        key = f"{vehicle_id}:{index}:{tls_id}:{link_index}"
        previous_event = _sumo_auto_priority_events.get(key)

        if previous_event is not None:
            cancelled_coordination = (
                previous_event.get("source")
                == "automatic_coordination"
                and previous_event.get("status") == "cancelled"
            )

            if not cancelled_coordination:
                continue

       

        # Retry on a later step if another request owns the signal.
        if tls_id in _sumo_emergency_reservations:
            continue

        outgoing = route[index + 1]

        usable = any(
            "emergency" not in conn.lane.getDisallowed(
                f"{outgoing}_{lane_index}"
            )
            for lane_index in range(
                conn.edge.getLaneNumber(outgoing)
            )
        )

        if not usable:
            continue

        try:
            request_sumo_signal_priority(
                tls_id,
                incoming,
                outgoing,
                priority_duration=15.0,
                vehicle_id=vehicle_id
            )

            event = _sumo_emergency_reservations[tls_id]
            event["source"] = "automatic"
            event["early_green"] = _sumo_auto_priority_early_green
            event["distance_at_request_m"] = distance

            # Retain the record as its lifecycle status changes.
            _sumo_auto_priority_events[key] = event

        except (ValueError, traci.TraCIException) as exc:
            _sumo_auto_priority_events[key] = {
                "vehicle_id": vehicle_id,
                "traffic_light_id": tls_id,
                "status": "failed",
                "requested_at": conn.simulation.getTime(),
                "error": str(exc)
            }
_sumo_auto_priority_coordinated = False

def get_sumo_auto_priority_status():
    with _sumo_lock:
        return {
            "enabled": _sumo_auto_priority_enabled,
            "trigger_distance_m": 200,
            "early_green": _sumo_auto_priority_early_green,
            "coordination_requested": _sumo_auto_priority_coordinated,
            "extension_seconds": 15,
            "events": [
                dict(event)
                for event in _sumo_auto_priority_events.values()
            ]
        }


def set_sumo_auto_priority(
    enabled,
    early_green=False,
    coordinated=False
):
    global _sumo_auto_priority_enabled
    global _sumo_auto_priority_early_green
    global _sumo_auto_priority_coordinated

    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        _sumo_auto_priority_enabled = bool(enabled)
        _sumo_auto_priority_early_green = bool(early_green)
        _sumo_auto_priority_coordinated = (
            bool(enabled) and bool(coordinated)
        )

        return get_sumo_auto_priority_status()
def _reroute_vehicles_around_closures(conn, incidents, retry_state):
    """
    Reroute affected vehicles automatically.
    Runs in the worker thread while holding _sumo_lock.
    """
    from app.services.sumo_routing import reroute_sumo_vehicle

    closed_edges = frozenset(
        incident["edge_id"]
        for incident in incidents
        if incident["incident_type"].strip().lower()
        == "road_closure"
    )

    # A changed closure set allows immediate retries.
    if retry_state.get("closed_edges") != closed_edges:
        retry_state.clear()
        retry_state["closed_edges"] = closed_edges
        retry_state["vehicles"] = {}

    attempts = retry_state.setdefault("vehicles", {})

    if not closed_edges:
        attempts.clear()
        return

    now = conn.simulation.getTime()
    active_ids = set(conn.vehicle.getIDList())

    # Remove records for vehicles that have left the network.
    for vehicle_id in list(attempts):
        if vehicle_id not in active_ids:
            del attempts[vehicle_id]

    for vehicle_id in sorted(active_ids):
        remaining = []
        try:
            current_edge = conn.vehicle.getRoadID(vehicle_id)

            # Retry on a later refresh after leaving the junction.
            if not current_edge or current_edge.startswith(":"):
                continue

            route = list(conn.vehicle.getRoute(vehicle_id))
            route_index = conn.vehicle.getRouteIndex(vehicle_id)

            if route_index < 0 or not route:
                continue

            remaining = route[route_index:]

            # The current road is excluded: allow vehicles to exit it.
            affected = closed_edges.intersection(remaining[1:])

            if not affected:
                attempts.pop(vehicle_id, None)
                continue

            previous = attempts.get(vehicle_id)
            signature = tuple(remaining)

            # Retry unsuccessful requests every 5 simulated seconds.
            if (
                previous is not None
                and previous["route"] == signature
                and now - previous["time"] < 5
            ):
                continue

            result = reroute_sumo_vehicle(
                conn,
                vehicle_id,
                closed_edges=closed_edges
            )

            if not (
                result["destination_preserved"]
                and result["route_matches_request"]
                and not closed_edges.intersection(
                    result["remaining_route"][1:]
                )
            ):
                raise ValueError(
                    "Assigned route failed closure verification"
                )

            attempts.pop(vehicle_id, None)

            print(
                f"[AUTO REROUTE] time={now:.0f}, "
                f"vehicle={vehicle_id}, "
                f"before={result['original_remaining_route']}, "
                f"after={result['remaining_route']}",
                flush=True
            )

        except Exception as exc:
            # One failed reroute must not stop the simulation.
            message = str(exc)
            previous = attempts.get(vehicle_id)

            if previous is None or previous.get("error") != message:
                print(
                    f"[AUTO REROUTE WAITING] time={now:.0f}, "
                    f"vehicle={vehicle_id}, reason={message}",
                    flush=True
                )

            attempts[vehicle_id] = {
                "time": now,
                "route": tuple(remaining),
                "error": message
            }
def _simulation_worker():
    global _sumo_state, _sumo_connection
    global _sumo_latest, _sumo_error

    original_incident_speeds = {}
    original_closure_permissions = {}
    closure_reroute_state = {}
    active_incidents = []
    next_incident_refresh = 0.0

    try:
        while True:
            with _sumo_lock:
                if _sumo_state in (
                    "stopped",
                    "completed",
                    "error"
                ):
                    break

            # Read database information outside the SUMO lock.
            refresh_incidents = (
                time.monotonic() >= next_incident_refresh
            )

            if refresh_incidents:
                session = get_db()

                try:
                    db = next(session)
                    active_incidents = (
                        get_active_sumo_incident_effects(db)
                    )
                finally:
                    session.close()

                next_incident_refresh = time.monotonic() + 1.0

            with _sumo_lock:
                if _sumo_state in (
                    "stopped",
                    "completed",
                    "error"
                ):
                    break

                if refresh_incidents:
                    _apply_sumo_accident_effects(
                        _sumo_connection,
                        active_incidents,
                        original_incident_speeds
                    )

                    _apply_sumo_closure_effects(
                        _sumo_connection,
                        active_incidents,
                        original_closure_permissions
                    )
                    _reroute_vehicles_around_closures(
                        _sumo_connection,
                        active_incidents,
                        closure_reroute_state
                    )

                if _sumo_state == "paused":
                    should_wait = True

                else:
                    should_wait = False
                    _update_sumo_emergency_priority(
                        _sumo_connection
                    )

                    _process_sumo_commands()
                    _update_sumo_emergency_priority(
                        _sumo_connection
                    )

                    _request_automatic_sumo_priority(
                        _sumo_connection
                    )
                    _request_sumo_downstream_priority(
                        _sumo_connection
                    )

                    # Activate newly requested priority if already green.
                    _update_sumo_emergency_priority(
                        _sumo_connection
                    )

                    _process_sumo_commands()

                    _sumo_connection.simulationStep()
                    _update_sumo_emergency_priority(
                        _sumo_connection
                    )

                    _collect_performance_metrics(
                        _sumo_connection
                    )

                    if _sumo_adaptive_enabled:
                        _run_adaptive_control(
                            _sumo_connection
                        )

                    if _sumo_mode == "adaptive_v3":
                        _check_v3_cycle_boundaries(
                            _sumo_connection
                        )
                    update_signal_markers(
                        _sumo_connection
                    )

                    _sumo_latest = _get_snapshot(
                        _sumo_connection
                    )


                  

                    if (
                        _sumo_latest["time"] >= SIMULATION_END
                        or
                        _sumo_connection.simulation.getMinExpectedNumber()
                        == 0
                    ):
                        _sumo_state = "completed"
                        break

            time.sleep(
                0.05 if should_wait else STEP_DELAY
            )

    except Exception as exc:
        with _sumo_lock:
            _sumo_error = str(exc)
            _sumo_state = "error"

    finally:
        with _sumo_lock:
            if _sumo_connection is not None:
                try:
                    _sumo_connection.close(wait=False)
                except Exception:
                    pass
                _sumo_emergency_reservations.clear()
                _sumo_connection = None

        original_incident_speeds.clear()
        original_closure_permissions.clear()

def start_interactive_sumo(gui=True, mode="fixed", scenario="medium"):
    global _sumo_adaptive_enabled
    global _sumo_auto_priority_early_green
    global _sumo_controller_version
    global _sumo_auto_priority_coordinated
    global _sumo_connection, _sumo_state
    global _sumo_arrived, _sumo_thread
    global _sumo_latest, _sumo_error
    global _sumo_performance
    global _sumo_auto_priority_enabled
    global _sumo_previous_phases
    _sumo_previous_phases = {}
    global _sumo_mode
    global _sumo_v3_pending_updates
    _sumo_v3_pending_updates = {}

    if mode not in ("fixed", "adaptive", "adaptive_v3"):
        raise ValueError(
            "Mode must be 'fixed', 'adaptive', or 'adaptive_v3'"
        )

    if scenario not in ("low", "medium", "high"):
        raise ValueError("Scenario must be 'low', 'medium', or 'high'")

    with _sumo_lock:
        if _sumo_thread is not None and _sumo_thread.is_alive():
            raise RuntimeError("SUMO worker is already active")

        if _sumo_connection is not None:
            raise RuntimeError("SUMO is already connected")

        binary = sumolib.checkBinary(
            "sumo-gui" if gui else "sumo"
        )

        _sumo_adaptive_enabled = mode in ("adaptive", "adaptive_v3")

        _sumo_controller_version = (
            "v3" if mode == "adaptive_v3" else "v2"
        )
        _sumo_emergency_reservations.clear()
        _sumo_emergency_results.clear()
        _sumo_auto_priority_enabled = False
        _sumo_auto_priority_coordinated = False
        _sumo_auto_priority_early_green = False
        _sumo_auto_priority_early_green = False
        _sumo_auto_priority_events.clear()
        _sumo_arrived = 0
        _sumo_latest = {}
        _sumo_error = None
        _sumo_mode = mode
        

        _sumo_performance = {
            "total_waiting_time": 0.0,
            "total_time_loss": 0.0,
            "queue_sum": 0,
            "samples": 0,
            "total_arrived": 0
        }

        _sumo_state = "starting"

        _sumo_thread = threading.Thread(
            target=_start_and_run_sumo,
            args=(binary, scenario, mode),
            daemon=True
        )
        _sumo_thread.start()

        return {
            "status": "starting",
            "mode": mode,
            "scenario": scenario,
            "message": (
                f"SUMO simulation is starting in "
                f"{mode} mode with {scenario} traffic"
            )
        }



def _start_and_run_sumo(binary, scenario="medium", mode="fixed"):
    global _sumo_connection, _sumo_state, _sumo_error
    global _sumo_adaptive_last_update
    global _sumo_adaptive_latest
    _sumo_adaptive_last_update = -30
    _sumo_adaptive_latest = None
    try:
        
        results_dir = BASE_DIR / "sumo" / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Select the traffic-demand file.
        route_file = (
            BASE_DIR / "sumo" / f"city_{scenario}.rou.xml"
        )

        if not route_file.exists():
            raise FileNotFoundError(
                f"SUMO route file not found: {route_file}"
            )

        # Create a separate output file for every experiment.
        tripinfo_file = (
            results_dir / f"{scenario}_{mode}_tripinfo.xml"
        )

        traci.start(
            [
                 binary,
                 "-c", str(SUMO_CONFIG),
                 "--route-files", str(route_file),
                 "--seed", "23423",
                 "--random", "false",
                 "--ignore-route-errors", "true",
                 "--time-to-teleport", "-1",
                 "--start",
                 "--quit-on-end",
                 "--tripinfo-output", str(tripinfo_file),
                 "--tripinfo-output.write-unfinished", "true",
                 "--error-log", str(results_dir / "sumo_errors.log"),
                 "--log", str(results_dir / "sumo_run.log")
                
            ],
            label="tsms_auto"
        )


        conn = traci.getConnection("tsms_auto")

        with _sumo_lock:
            _sumo_connection = conn

            if _sumo_state == "stopped":
                return

            _sumo_state = "running"

        _simulation_worker()

    except Exception as exc:
        with _sumo_lock:
            _sumo_error = str(exc)
            _sumo_state = "error"


def step_interactive_sumo():
    raise RuntimeError(
        "Automatic simulation is enabled. "
        "Use GET /sumo/status instead."
    )


def pause_interactive_sumo():
    global _sumo_state

    with _sumo_lock:
        if _sumo_state != "running":
            raise RuntimeError("No running simulation")

        _sumo_state = "paused"
        return {"status": "paused"}


def resume_interactive_sumo():
    global _sumo_state

    with _sumo_lock:
        if _sumo_state != "paused":
            raise RuntimeError("No paused simulation")

        _sumo_state = "running"
        return {"status": "running"}


def stop_interactive_sumo():
    global _sumo_state

    with _sumo_lock:
        _sumo_state = "stopped"

    return {
        "status": "stopping",
        "message": "SUMO worker is shutting down"
    }


def get_interactive_sumo_status():
    with _sumo_lock:
        return {
            "status": _sumo_state,
            "connected": _sumo_connection is not None,
            "simulation": dict(_sumo_latest),
            "error": _sumo_error
        }

# ======================================================
# SUMO TRAFFIC LIGHT CONTROL
# ======================================================

def get_sumo_traffic_lights():
    with _sumo_lock:
        if _sumo_connection is None:
            raise RuntimeError("Start SUMO first")

        conn = _sumo_connection

        return {
            "traffic_lights": list(
                conn.trafficlight.getIDList()
            )
        }


def get_sumo_traffic_light(traffic_light_id):
    with _sumo_lock:
        if _sumo_connection is None:
            raise RuntimeError("Start SUMO first")

        conn = _sumo_connection

        if traffic_light_id not in conn.trafficlight.getIDList():
            raise ValueError("Traffic light not found")

        return {
            "intersection": traffic_light_id,
            "phase": conn.trafficlight.getPhase(
                traffic_light_id
            ),
            "state": conn.trafficlight.getRedYellowGreenState(
                traffic_light_id
            ),
            "program": conn.trafficlight.getProgram(
                traffic_light_id
            )
        }


def change_sumo_traffic_light_phase(
    traffic_light_id,
    phase_index
):
    with _sumo_lock:
        if _sumo_connection is None:
            raise RuntimeError("Start SUMO first")

        conn = _sumo_connection

        if traffic_light_id not in conn.trafficlight.getIDList():
            raise ValueError("Traffic light not found")

        programs = conn.trafficlight.getAllProgramLogics(
            traffic_light_id
        )

        active_program = conn.trafficlight.getProgram(
            traffic_light_id
        )

        program = next(
            (
                p for p in programs
                if p.programID == active_program
            ),
            None
        )

        if program is None:
            raise RuntimeError(
                "Active traffic light program not found"
            )

        if not 0 <= phase_index < len(program.phases):
            raise ValueError("Invalid phase index")

        conn.trafficlight.setPhase(
            traffic_light_id,
            phase_index
        )

        return {
            "intersection": traffic_light_id,
            "phase": conn.trafficlight.getPhase(
                traffic_light_id
            ),
            "state": conn.trafficlight.getRedYellowGreenState(
                traffic_light_id
            )
        }

def get_sumo_traffic_light_phases(traffic_light_id):
    with _sumo_lock:
        if _sumo_connection is None:
            raise RuntimeError("Start SUMO first")

        conn = _sumo_connection

        if traffic_light_id not in conn.trafficlight.getIDList():
            raise ValueError("Traffic light not found")

        active_program = conn.trafficlight.getProgram(
            traffic_light_id
        )

        programs = conn.trafficlight.getAllProgramLogics(
            traffic_light_id
        )

        program = next(
            (p for p in programs
             if p.programID == active_program),
            None
        )

        if program is None:
            raise RuntimeError("Active program not found")

        return {
            "intersection": traffic_light_id,
            "program": active_program,
            "current_phase": conn.trafficlight.getPhase(
                traffic_light_id
            ),
            "phases": [
                {
                    "index": index,
                    "duration": phase.duration,
                    "state": phase.state
                }
                for index, phase in enumerate(program.phases)
            ]
        }


def set_sumo_fixed_plan(
    traffic_light_id,
    green_phase_0,
    green_phase_2
):
    global _sumo_next_command_id

    if not (5 <= green_phase_0 <= 120):
        raise ValueError("First green duration must be 5–120 seconds")

    if not (5 <= green_phase_2 <= 120):
        raise ValueError("Second green duration must be 5–120 seconds")

    with _sumo_lock:
        if _sumo_connection is None or _sumo_state != "running":
            raise RuntimeError("SUMO must be running")

        # Validation uses the latest traffic light IDs cached
        # by the SUMO worker, if available.
        _sumo_next_command_id += 1
        command_id = _sumo_next_command_id

        _sumo_commands.append({
            "id": command_id,
            "type": "fixed_plan",
            "intersection": traffic_light_id,
            "green_0": green_phase_0,
            "green_2": green_phase_2
        })

        _sumo_command_results[command_id] = {
            "command_id": command_id,
            "status": "queued",
            "intersection": traffic_light_id
        }

    return dict(_sumo_command_results[command_id])
def get_sumo_command_result(command_id):
    with _sumo_lock:
        result = _sumo_command_results.get(command_id)

        if result is None:
            raise ValueError("Command not found")

        return dict(result)
def set_adaptive_mode(enabled: bool):
    global _sumo_adaptive_enabled
    global _sumo_adaptive_last_update
    global _sumo_adaptive_latest

    with _sumo_lock:
        _sumo_adaptive_enabled = enabled

        if enabled:
            # Force a new decision on the next simulation step.
            _sumo_adaptive_last_update = -30
            _sumo_adaptive_latest = None

        return {
            "mode": "adaptive" if enabled else "fixed",
            "adaptive_enabled": _sumo_adaptive_enabled
        }


def get_adaptive_status():
    with _sumo_lock:
        return {
            "mode": (
                f"adaptive_{_sumo_controller_version}"
                if _sumo_adaptive_enabled
                else "fixed"
),            "adaptive_enabled": _sumo_adaptive_enabled,
            "latest_decision": _sumo_adaptive_latest
        }
# ======================================================
# SUMO PERFORMANCE RESULTS
# ======================================================

def get_sumo_performance():
    """
    Return live sampled metrics, or the final collected snapshot.
    """
    with _sumo_lock:
        metrics = dict(_sumo_performance)

        sampled_seconds = metrics.get("sampled_seconds", 0.0)

        average_queue = (
            metrics["queue_sum"] / sampled_seconds
            if sampled_seconds > 0
            else 0.0
        )

        if not _sumo_adaptive_enabled:
            control_mode = "fixed"
        elif _sumo_controller_version == "v3":
            control_mode = "adaptive_v3"
        else:
            control_mode = "adaptive"

        return {
            "simulation_status": _sumo_state,
            "simulation_time": _sumo_latest.get("time", 0),
            "control_mode": control_mode,
            "total_arrived": metrics["total_arrived"],
            "total_waiting_time": round(
                metrics["total_waiting_time"], 2
            ),
            "waiting_measure": "sampled stopped-vehicle seconds",
            "average_queue_length": round(average_queue, 2),
            "queue_measure": "mean stopped vehicles across the network",
            "current_vehicle_time_loss": round(
                metrics["total_time_loss"], 2
            ),
            "time_loss_scope": (
                "sum of accumulated time loss for vehicles "
                "active at the last sampled step"
            ),
            "samples": metrics["samples"],
            "sampled_simulation_seconds": round(sampled_seconds, 3)
        }




def _check_v3_cycle_boundaries(conn):
    """
    Detect V3 traffic-light cycle boundaries.

    At phase 3 -> phase 0:
    Apply any pending V3 green-time updates.

    Runs inside the SUMO worker thread.
    Caller must hold _sumo_lock.
    """

    global _sumo_previous_phases
    global _sumo_v3_pending_updates
    global _sumo_adaptive_latest

    intersections = ["A1", "B0", "B1", "B2", "C1"]

    sim_time = conn.simulation.getTime()

    for intersection in intersections:
        if intersection in _sumo_emergency_reservations:
            _sumo_previous_phases[intersection] = (
                conn.trafficlight.getPhase(intersection)
            )
            continue

        current_phase = conn.trafficlight.getPhase(
            intersection
        )

        previous_phase = _sumo_previous_phases.get(
            intersection
        )

        # Print whenever the traffic-light phase changes.
        if (
            previous_phase is not None
            and previous_phase != current_phase
        ):
            print(
                f"[V3 PHASE TRANSITION] "
                f"time={sim_time:.0f}, "
                f"intersection={intersection}, "
                f"phase={previous_phase}->{current_phase}",
                flush=True
            )

        # Detect the beginning of a new cycle.
        if previous_phase == 3 and current_phase == 0:

            print(
                f"[V3 CYCLE BOUNDARY] "
                f"time={sim_time:.0f}, "
                f"intersection={intersection}",
                flush=True
            )

            # Check whether V3 has a pending update.
            pending = _sumo_v3_pending_updates.get(
                intersection
            )

            if pending is not None:

                # Generate a unique command ID.
                command_id = max(
                    [0]
                    + list(_sumo_command_results.keys())
                    + [
                        command["id"]
                        for command in _sumo_commands
                    ]
                ) + 1

                # Queue the pending signal update.
                _sumo_commands.append({
                    "id": command_id,
                    "intersection": intersection,
                    "green_0": pending["green_0"],
                    "green_2": pending["green_2"]
                })

                # Apply the update in the worker thread.
                _process_sumo_commands()
                # Synchronize the current phase-0 green duration.
                if conn.trafficlight.getPhase(intersection) != 0:
                    raise RuntimeError(
                        f"Unexpected phase after V3 update at {intersection}"
                    )

                conn.trafficlight.setPhaseDuration(
                    intersection,
                    pending["green_0"]
                )
                phase_after = conn.trafficlight.getPhase(intersection)

                next_switch = conn.trafficlight.getNextSwitch(
                    intersection
                )

                remaining_green = next_switch - sim_time

                print(
                    f"[V3 GREEN CHECK] {intersection}: "
                    f"phase={phase_after}, "
                    f"remaining_green={remaining_green:.1f}s, "
                    f"requested_green={pending['green_0']}s",
                    flush=True
                )

                result = _sumo_command_results.get(
                    command_id
                )

                if (
                    result is None
                    or result["status"] != "applied"
                ):
                    raise RuntimeError(
                        f"V3 cycle-boundary update failed "
                        f"at {intersection}: {result}"
                    )

                # Read back the actual SUMO signal program.
                active_program_id = conn.trafficlight.getProgram(
                    intersection
                )

                active_program = next(
                    p for p in conn.trafficlight.getAllProgramLogics(
                        intersection
                    )
                    if p.programID == active_program_id
                )

                actual_green_0 = active_program.phases[0].duration
                actual_green_2 = active_program.phases[2].duration

                verified = (
                    abs(
                        actual_green_0 - pending["green_0"]
                    ) < 0.001
                    and abs(
                        actual_green_2 - pending["green_2"]
                    ) < 0.001
                )

                # Update the V3 dashboard decision.
                if (
                    isinstance(_sumo_adaptive_latest, dict)
                    and intersection in _sumo_adaptive_latest
                ):
                    _sumo_adaptive_latest[intersection].update({
                        "actual_green_0": actual_green_0,
                        "actual_green_2": actual_green_2,
                        "verified": verified,
                        "status": "applied"
                    })

                print(
                    f"[V3 APPLIED] "
                    f"time={sim_time:.0f}, "
                    f"intersection={intersection}, "
                    f"green=({actual_green_0}, "
                    f"{actual_green_2}), "
                    f"verified={verified}",
                    flush=True
                )

                # Remove the applied update.
                del _sumo_v3_pending_updates[intersection]

        _sumo_previous_phases[intersection] = (
            conn.trafficlight.getPhase(intersection)
        )
def optimize_live_sumo_route(start_id, destination_id):
    """
    Calculate a traffic-aware route using the
    currently running SUMO simulation.
    """
    from app.services.sumo_routing import (
        build_live_sumo_connections,
        build_sumo_route
    )

    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError(
                "No active SUMO simulation"
            )

        if _sumo_connection is None:
            raise RuntimeError(
                "SUMO connection is unavailable"
            )

        connections = build_live_sumo_connections(
            _sumo_connection
        )

        return build_sumo_route(
            connections,
            start_id,
            destination_id
        )
def get_live_sumo_vehicles():
    """
    Return vehicles currently present in SUMO
    and their assigned routes.
    """
    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError(
                "No active SUMO simulation"
            )

        if _sumo_connection is None:
            raise RuntimeError(
                "SUMO connection is unavailable"
            )

        conn = _sumo_connection
        vehicles = []

        for vehicle_id in conn.vehicle.getIDList():
            vehicles.append({
                "vehicle_id": vehicle_id,
                "current_edge": conn.vehicle.getRoadID(
                    vehicle_id
                ),
                "route": list(
                    conn.vehicle.getRoute(vehicle_id)
                ),
                "route_index": conn.vehicle.getRouteIndex(
                    vehicle_id
                )
            })

        return {
            "simulation_time": conn.simulation.getTime(),
            "vehicle_count": len(vehicles),
            "vehicles": vehicles
        }
def reroute_live_sumo_vehicle(vehicle_id, db):
    # Read incident data outside the SUMO lock.
    incident_delays = get_active_sumo_incident_delays(db)
    incidents = get_active_sumo_incident_effects(db)

    closed_edges = {
        incident["edge_id"]
        for incident in incidents
        if incident["incident_type"].strip().lower()
        == "road_closure"
    }

    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError(
                "No active SUMO simulation"
            )

        if _sumo_connection is None:
            raise RuntimeError(
                "SUMO connection is unavailable"
            )

        return reroute_sumo_vehicle(
            _sumo_connection,
            vehicle_id,
            incident_delays=incident_delays,
            closed_edges=closed_edges
        )
def get_live_sumo_road(edge_id):
    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        conn = _sumo_connection

        if (
            edge_id.startswith(":")
            or edge_id not in conn.edge.getIDList()
        ):
            raise ValueError("Unknown or internal road ID")

        lanes = []

        for index in range(conn.edge.getLaneNumber(edge_id)):
            lane_id = f"{edge_id}_{index}"

            lanes.append({
                "lane_id": lane_id,
                "max_speed_m_s": conn.lane.getMaxSpeed(lane_id),
                "allowed_classes": list(
                    conn.lane.getAllowed(lane_id)
                ),
                "disallowed_classes": list(
                    conn.lane.getDisallowed(lane_id)
                )
            })
        return {
            "edge_id": edge_id,
            "simulation_time": conn.simulation.getTime(),
            "lanes": lanes
        }
def inspect_sumo_priority_movement(
    traffic_light_id,
    incoming_edge,
    outgoing_edge
):
    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        conn = _sumo_connection

        if traffic_light_id not in conn.trafficlight.getIDList():
            raise ValueError("Unknown traffic-light ID")

        road_ids = set(conn.edge.getIDList())

        if (
            incoming_edge not in road_ids
            or outgoing_edge not in road_ids
        ):
            raise ValueError("Unknown incoming or outgoing road")

        return _find_sumo_priority_phase(
            conn,
            traffic_light_id,
            incoming_edge,
            outgoing_edge
        )
def request_sumo_signal_priority(
    traffic_light_id,
    incoming_edge,
    outgoing_edge,
    priority_duration=15.0,
    vehicle_id=None,
    downstream=False
):
    import math
    import uuid

    duration = float(priority_duration)

    if not math.isfinite(duration) or not 1 <= duration <= 60:
        raise ValueError(
            "Priority extension must be between 1 and 60 seconds"
        )

    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        conn = _sumo_connection
        vehicle_signal_index = None
        if downstream and vehicle_id is None:
            raise ValueError(
                "Downstream priority requires an emergency vehicle"
            )

        if vehicle_id is not None:
            if vehicle_id not in conn.vehicle.getIDList():
                raise ValueError("Emergency vehicle is not active")

            if conn.vehicle.getVehicleClass(vehicle_id) != "emergency":
                raise ValueError(
                    "Selected vehicle is not an emergency vehicle"
                )

            if downstream:
                movements = _map_sumo_upcoming_movements(
                    conn, vehicle_id
                )

                matched = next(
                    (
                        item for item in movements
                        if item["traffic_light_id"] == traffic_light_id
                        and item["incoming_edge"] == incoming_edge
                        and item["outgoing_edge"] == outgoing_edge
                    ),
                    None
                )

                if matched is None:
                    raise ValueError(
                        "Requested downstream movement is not "
                        "among the vehicle's next two signals"
                    )

                vehicle_signal_index = matched["signal_index"]

            else:
                route = list(conn.vehicle.getRoute(vehicle_id))
                index = conn.vehicle.getRouteIndex(vehicle_id)

                if (
                    conn.vehicle.getRoadID(vehicle_id) != incoming_edge
                    or index < 0
                    or index + 1 >= len(route)
                    or route[index + 1] != outgoing_edge
                ):
                    raise ValueError(
                        "Requested movement does not match the vehicle's "
                        "current road and next route edge"
                    )

                upcoming = conn.vehicle.getNextTLS(vehicle_id)

                if (
                    not upcoming
                    or upcoming[0][0] != traffic_light_id
                    or upcoming[0][2] < 0
                ):
                    raise ValueError(
                        "Requested signal is not ahead of this vehicle"
                    )

                vehicle_signal_index = upcoming[0][1]


       
        if traffic_light_id not in conn.trafficlight.getIDList():
            raise ValueError("Unknown traffic-light ID")

        if traffic_light_id in _sumo_emergency_reservations:
            raise RuntimeError(
                "This signal already has an emergency reservation"
            )

        movement = _find_sumo_priority_phase(
            conn,
            traffic_light_id,
            incoming_edge,
            outgoing_edge
        )
        if (
            vehicle_signal_index is not None
            and vehicle_signal_index not in movement["signal_indices"]
        ):
            raise ValueError(
                "Vehicle's actual movement has no selected protected green"
            )

        program = next(
            logic
            for logic in conn.trafficlight.getAllProgramLogics(
                traffic_light_id
            )
            if logic.programID == movement["program_id"]
        )

        # Support the existing static, four-phase city programs.
        if (
            program.type != 0
            or len(program.phases) != 4
            or movement["phase_index"] not in (0, 2)
        ):
            raise ValueError(
                "Priority requires a static four-phase signal program"
            )
        states = [
            phase.state for phase in program.phases
        ]

        state_length = len(states[0])

        if (
            state_length == 0
            or any(len(state) != state_length for state in states)
        ):
            raise ValueError("Inconsistent signal-state lengths")

        # Some movements remain green throughout the whole program.
        constant_green_indices = {
            index
            for index in range(state_length)
            if all(state[index] == "G" for state in states)
        }

        for phase_index in (1, 3):
            state = states[phase_index]

            changing_green_indices = {
                index
                for index, character in enumerate(state)
                if character.lower() == "g"
                and index not in constant_green_indices
            }

            if (
                "y" not in state.lower()
                or changing_green_indices
                or program.phases[phase_index].duration <= 0
            ):
                raise ValueError(
                    "Invalid yellow transition phase "
                    f"at index {phase_index}"
                )

        
        now = conn.simulation.getTime()
        cycle_time = sum(
            phase.duration for phase in program.phases
        )
        remaining = max(
            0.0,
            conn.trafficlight.getNextSwitch(traffic_light_id) - now
        )

        request = {
            **movement,
            "request_id": str(uuid.uuid4()),
            "incoming_edge": incoming_edge,
            "outgoing_edge": outgoing_edge,
            "priority_duration": duration,
            "requested_at": now,
            "deadline": now + remaining + 2 * cycle_time,
            "status": "waiting_green",
            "vehicle_id": vehicle_id,
            "downstream": bool(downstream),
        }

        _sumo_emergency_results.pop(traffic_light_id, None)
        _sumo_emergency_reservations[traffic_light_id] = request

        return dict(request)


def get_sumo_priority_status():
    with _sumo_lock:
        return {
            "simulation_state": _sumo_state,
            "simulation_time": (
                _sumo_connection.simulation.getTime()
                if _sumo_connection is not None
                else None
            ),
            "active": {
                tls_id: dict(request)
                for tls_id, request
                in _sumo_emergency_reservations.items()
            },
            "last_results": {
                tls_id: dict(result)
                for tls_id, result
                in _sumo_emergency_results.items()
            }
        }
def add_sumo_test_emergency_vehicle(depart_time=None):
    import uuid

    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        conn = _sumo_connection
        type_id = "tsms_emergency"

        if type_id not in conn.vehicletype.getIDList():
            raise ValueError(
                "Emergency type not loaded. Restart SUMO "
                "using the medium scenario."
            )
        edges = [
            "B0B1",
            "B1B2",
            "B2A2",
            "A2A1",
            "A1A0",
            "A0B0",
            "B0C0",
            "C0C1",
            "C1C2",
        ]

      

        # Check live lane restrictions before requesting insertion.
        for edge_id in edges:
            usable_lane = any(
                "emergency" not in conn.lane.getDisallowed(
                    f"{edge_id}_{index}"
                )
                for index in range(
                    conn.edge.getLaneNumber(edge_id)
                )
            )

            if not usable_lane:
                raise ValueError(
                    f"Road {edge_id} does not allow emergency vehicles"
                )
        now = conn.simulation.getTime()
        departure = "now"

        if depart_time is not None:
            import math

            scheduled_time = float(depart_time)

            if (
                not math.isfinite(scheduled_time)
                or scheduled_time <= now
            ):
                raise ValueError(
                    "Scheduled departure must be later "
                    "than the current simulation time"
                )

            departure = str(scheduled_time)

        suffix = uuid.uuid4().hex[:12]
        if depart_time is not None:
            vehicle_id = "emergency_comparison"
            route_id = "emergency_comparison_route"
        else:
            vehicle_id = f"emergency_{suffix}"
            route_id = f"emergency_route_{suffix}"
       
        conn.route.add(route_id, edges)

        conn.vehicle.add(
            vehID=vehicle_id,
            routeID=route_id,
            typeID=type_id,
            depart=departure,
            departLane="best",
            departSpeed="0"
        )

        return {
            "status": "insertion_requested",
            "vehicle_id": vehicle_id,
            "type_id": type_id,
            "route": edges,
            "requested_at": conn.simulation.getTime(),
            "signal_priority_enabled": _sumo_auto_priority_enabled,
            "coordination_requested": _sumo_auto_priority_coordinated,
           
            "scheduled_departure": departure,
        }



def get_sumo_emergency_arrival_preview():
    """
    Read-only preview. Does not request priority or change signals.
    """
    with _sumo_lock:
        if _sumo_state not in ("running", "paused"):
            raise RuntimeError("No active SUMO simulation")

        if _sumo_connection is None:
            raise RuntimeError("SUMO connection is unavailable")

        conn = _sumo_connection
        now = conn.simulation.getTime()
        vehicles = []

        for vehicle_id in conn.vehicle.getIDList():
            if conn.vehicle.getVehicleClass(vehicle_id) != "emergency":
                continue

            speed = conn.vehicle.getSpeed(vehicle_id)
            signals = []

            for tls_id, link_index, distance, state in (
                conn.vehicle.getNextTLS(vehicle_id)[:2]
            ):
                if distance < 0:
                    continue

                # A stopped vehicle has no useful constant-speed ETA.
                travel_seconds = distance / speed if speed > 0.1 else None

                signals.append({
                    "traffic_light_id": tls_id,
                    "signal_index": link_index,
                    "distance_m": round(distance, 3),
                    "signal_state": state,
                    "estimated_seconds_to_signal": (
                        round(travel_seconds, 3)
                        if travel_seconds is not None else None
                    ),
                    "estimated_arrival_time": (
                        round(now + travel_seconds, 3)
                        if travel_seconds is not None else None
                    ),
                })

            vehicles.append({
                "vehicle_id": vehicle_id,
                "current_edge": conn.vehicle.getRoadID(vehicle_id),
                "speed_m_s": round(speed, 3),
                "upcoming_signals": signals,
                "mapped_movements": _map_sumo_upcoming_movements(
                    conn, vehicle_id
                ),
            })

        return {
            "simulation_time": now,
            "simulation_state": _sumo_state,
            "estimate_method": "distance divided by current vehicle speed",
            "limitations": (
                "Estimates exclude future acceleration, queues and signal "
                "waiting. Null means the vehicle is stopped or nearly stopped."
            ),
            "vehicles": vehicles,
        }
def _map_sumo_upcoming_movements(conn, vehicle_id):
    """
    Map the next two signals to ordered movements on the vehicle route.
    Read-only. Caller holds the SUMO lock.
    """
    route = list(conn.vehicle.getRoute(vehicle_id))
    cursor = conn.vehicle.getRouteIndex(vehicle_id)

    if cursor < 0:
        return []

    movements = []

    for tls_id, link_index, distance, state in (
        conn.vehicle.getNextTLS(vehicle_id)[:2]
    ):
        if distance < 0:
            continue

        controlled_links = conn.trafficlight.getControlledLinks(tls_id)

        if not 0 <= link_index < len(controlled_links):
            raise ValueError(f"Invalid signal index at {tls_id}")

        edge_pairs = {
            (
                conn.lane.getEdgeID(incoming_lane),
                conn.lane.getEdgeID(outgoing_lane),
            )
            for incoming_lane, outgoing_lane, via_lane
            in controlled_links[link_index]
        }

        matched_index = next(
            (
                index
                for index in range(cursor, len(route) - 1)
                if (route[index], route[index + 1]) in edge_pairs
            ),
            None,
        )

        if matched_index is None:
            raise ValueError(
                f"Cannot map signal {tls_id} to the remaining route"
            )

        incoming = route[matched_index]
        outgoing = route[matched_index + 1]

        protected = _find_sumo_priority_phase(
            conn, tls_id, incoming, outgoing
        )

        if link_index not in protected["signal_indices"]:
            raise ValueError(
                f"Actual movement at {tls_id} has no selected protected green"
            )

        movements.append({
            **protected,
            "incoming_edge": incoming,
            "outgoing_edge": outgoing,
            "route_index": matched_index,
            "signal_index": link_index,
            "distance_m": round(distance, 3),
        })

        cursor = matched_index + 1

    return movements

def _request_sumo_downstream_priority(conn):
    """Worker only; caller holds _sumo_lock."""
    if not (
        _sumo_auto_priority_enabled
        and _sumo_auto_priority_coordinated
    ):
        return

    for vehicle_id in conn.vehicle.getIDList():
        if conn.vehicle.getVehicleClass(vehicle_id) != "emergency":
            continue

        current_edge = conn.vehicle.getRoadID(vehicle_id)

        if not current_edge or current_edge.startswith(":"):
            continue

        try:
            movements = _map_sumo_upcoming_movements(
                conn, vehicle_id
            )

            if len(movements) < 2:
                continue

            # The first signal continues using existing automatic priority.
            movement = movements[1]
            tls_id = movement["traffic_light_id"]

            # Use the target route index so the key stays the same
            # when this downstream movement becomes the next movement.
            key = (
                f"{vehicle_id}:{movement['route_index']}:"
                f"{tls_id}:{movement['signal_index']}"
            )

            if key in _sumo_auto_priority_events:
                continue

            if tls_id in _sumo_emergency_reservations:
                continue

            usable = any(
                "emergency" not in conn.lane.getDisallowed(
                    f"{edge_id}_{lane_index}"
                )
                for edge_id in [movement["incoming_edge"]]
                for lane_index in range(
                    conn.edge.getLaneNumber(edge_id)
                )
            )

            outgoing_usable = any(
                "emergency" not in conn.lane.getDisallowed(
                    f"{movement['outgoing_edge']}_{lane_index}"
                )
                for lane_index in range(
                    conn.edge.getLaneNumber(
                        movement["outgoing_edge"]
                    )
                )
            )

            if not usable or not outgoing_usable:
                continue

            request_sumo_signal_priority(
                tls_id,
                movement["incoming_edge"],
                movement["outgoing_edge"],
                priority_duration=15.0,
                vehicle_id=vehicle_id,
                downstream=True
            )

            event = _sumo_emergency_reservations[tls_id]
            event.update({
                "source": "automatic_coordination",
                "early_green": _sumo_auto_priority_early_green,
                "distance_at_request_m": movement["distance_m"],
                "activation_ready": False,
            })

            _sumo_auto_priority_events[key] = event

        except (ValueError, traci.TraCIException) as exc:
            # A mapping problem must not terminate the SUMO worker.
            print(
                f"[SUMO COORDINATION] {vehicle_id}: {exc}",
                flush=True
            )