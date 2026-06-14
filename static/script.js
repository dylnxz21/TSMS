const API_BASE = "";

async function createScenario() {
    const data = {
        name: document.getElementById("scenarioName").value,
        duration: Number(document.getElementById("duration").value)
    };

    const response = await fetch(`${API_BASE}/scenarios`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("scenarioResult").textContent =
        JSON.stringify(result, null, 2);
}

async function runSimulation() {
    const intersectionId = Number(document.getElementById("intersectionId").value);
    const planId = Number(document.getElementById("planId").value);
    const scenarioId = Number(document.getElementById("scenarioId").value);

    const response = await fetch(
        `${API_BASE}/simulate/run?intersection_id=${intersectionId}&plan_id=${planId}&scenario_id=${scenarioId}`,
        {
            method: "POST",
            headers: {"Content-Type": "application/json"}
        }
    );

    const result = await response.json();
    document.getElementById("simulationResult").textContent =
        JSON.stringify(result, null, 2);
}

async function predictDelay() {
    const data = {
        run_type: "adaptive",
        duration: 600,
        north: 30,
        south: 25,
        east: 20,
        west: 18,
        ns_total: 55,
        ew_total: 38,
        total_inflow: 93,
        ns_green: 35,
        ew_green: 25,
        all_red: 5,
        min_green: 15,
        max_green: 60,
        review_interval: 30,
        service_time: 2
    };

    const response = await fetch(`${API_BASE}/ml/predict-delay`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("mlResult").textContent =
        JSON.stringify(result, null, 2);
}

async function createRoadConnection() {
    const data = {
        from_intersection_id: Number(document.getElementById("fromIntersectionId").value),
        to_intersection_id: Number(document.getElementById("toIntersectionId").value),
        travel_time: Number(document.getElementById("travelTime").value),
        distance: Number(document.getElementById("distance").value),
        queue_length: Number(document.getElementById("queueLength").value),
        average_delay: Number(document.getElementById("averageDelay").value)
    };

    const response = await fetch(`${API_BASE}/network/connections`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("connectionResult").textContent =
        JSON.stringify(result, null, 2);
}

async function optimizeRoute() {
    const data = {
        start_intersection_id: Number(document.getElementById("startIntersectionId").value),
        destination_intersection_id: Number(document.getElementById("destinationIntersectionId").value)
    };

    const response = await fetch(`${API_BASE}/network/routes/optimize`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("routeResult").textContent =
        JSON.stringify(result, null, 2);
}

async function runNetworkSimulation() {
    const response = await fetch(`${API_BASE}/network/simulate`, {
        method: "POST",
        headers: {"Content-Type": "application/json"}
    });

    const result = await response.json();
    document.getElementById("networkResult").textContent =
        JSON.stringify(result, null, 2);
}

async function createIncident() {
    const data = {
        connection_id: Number(document.getElementById("incidentConnectionId").value),
        incident_type: document.getElementById("incidentType").value,
        severity: Number(document.getElementById("incidentSeverity").value),
        description: document.getElementById("incidentDescription").value,
        active: true
    };

    const response = await fetch(`${API_BASE}/incidents/`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("incidentResult").textContent =
        JSON.stringify(result, null, 2);
}

async function optimizeSignals() {
    const data = {
        north: Number(document.getElementById("northFlow").value),
        south: Number(document.getElementById("southFlow").value),
        east: Number(document.getElementById("eastFlow").value),
        west: Number(document.getElementById("westFlow").value),
        cycle_time: Number(document.getElementById("cycleTime").value),
        all_red: Number(document.getElementById("allRed").value)
    };

    const response = await fetch(`${API_BASE}/signals/optimize`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("signalResult").textContent =
        JSON.stringify(result, null, 2);
}

async function activateGreenWave() {
    const routeText = document.getElementById("greenWaveRoute").value;

    const route = routeText
        .split(",")
        .map(id => Number(id.trim()))
        .filter(id => !isNaN(id));

    const data = {
        emergency_vehicle_type: document.getElementById("emergencyVehicleType").value,
        route: route,
        priority_duration: Number(document.getElementById("priorityDuration").value)
    };

    const response = await fetch(`${API_BASE}/emergency/green-wave`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });

    const result = await response.json();
    document.getElementById("greenWaveResult").textContent =
        JSON.stringify(result, null, 2);
}