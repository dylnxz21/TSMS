// ======================================================
// API CONFIGURATION
// ======================================================

const API_BASE = "";

let selectedLoginRole = null;

let simulationPlans = [];
let simulationScenarios = [];


// ======================================================
// AUTHENTICATION STORAGE
// ======================================================

function getToken() {
    return localStorage.getItem("tsms_access_token");
}

function getStoredUsername() {
    return localStorage.getItem("tsms_username");
}

function getStoredRole() {
    return localStorage.getItem("tsms_role");
}


// ======================================================
// AUTHENTICATED FETCH
// ======================================================

async function authenticatedFetch(url, options = {}) {

    const token = getToken();

    const headers = {
        ...(options.headers || {})
    };

    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(
        url,
        {
            ...options,
            headers
        }
    );

    if (response.status === 401) {

        alert(
            "Your login session has expired. Please login again."
        );

        logout();
    }

    return response;
}


// ======================================================
// SAFE JSON RESPONSE
// ======================================================

async function readResponseData(response) {

    try {
        return await response.json();
    }

    catch (error) {

        return {
            detail: "The server returned an invalid response."
        };
    }
}


// ======================================================
// DISPLAY API RESULT
// ======================================================

function displayResult(element, data) {

    if (!element) {
        return;
    }

    if (typeof data === "string") {
        element.textContent = data;
        return;
    }

    element.textContent =
        JSON.stringify(
            data,
            null,
            2
        );
}


// ======================================================
// LOGIN MODAL
// ======================================================

window.openLoginModal = function () {
    const modal = document.getElementById("loginModal");
    const username = document.getElementById("loginUsername");
    const password = document.getElementById("loginPassword");
    const message = document.getElementById("loginMessage");
    const roleDisplay = document.getElementById("selectedRoleDisplay");

    if (!modal) return;

    if (username) username.value = "";
    if (password) password.value = "";
    if (message) message.textContent = "";

    if (roleDisplay) {
        roleDisplay.className = "modal-role";
        roleDisplay.textContent = "TSMS Login";
    }

    modal.style.display = "flex";
    if (username) username.focus();
};





// ======================================================
// CLOSE LOGIN MODAL
// ======================================================

window.closeLoginModal =
function () {

    const modal =
        document.getElementById(
            "loginModal"
        );

    const message =
        document.getElementById(
            "loginMessage"
        );

    if (modal) {
        modal.style.display =
            "none";
    }

    if (message) {
        message.textContent =
            "";
    }

    selectedLoginRole =
        null;
};


// ======================================================
// LOGIN
// ======================================================

window.login = async function () {
    const usernameInput = document.getElementById("loginUsername");
    const passwordInput = document.getElementById("loginPassword");
    const message = document.getElementById("loginMessage");

    if (!usernameInput || !passwordInput || !message) return;
    if (window.tsmsLoginPending) return;

    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    if (!username || !password) {
        message.textContent = "Username and password are required.";
        return;
    }

    window.tsmsLoginPending = true;
    message.textContent = "Logging in...";

    try {
        const response = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        const data = await readResponseData(response);

        if (!response.ok) {
            message.textContent =
                typeof data.detail === "string"
                    ? data.detail
                    : "Login failed.";
            return;
        }

        if (
            typeof data.access_token !== "string"
            || !data.access_token.trim()
        ) {
            throw new Error("Login response has no access token.");
        }

        localStorage.setItem("tsms_access_token", data.access_token);
        localStorage.setItem("tsms_username", data.username || username);
        localStorage.removeItem("tsms_role");

        passwordInput.value = "";
        closeLoginModal();
        showApplication();

    } catch (error) {
        console.error("Login error:", error);
        message.textContent =
            "Unable to complete login. Please try again.";
    } finally {
        window.tsmsLoginPending = false;
    }
};
// ======================================================
// LOGOUT
// ======================================================

window.logout =
function () {

    localStorage.removeItem(
        "tsms_access_token"
    );

    localStorage.removeItem(
        "tsms_username"
    );

    localStorage.removeItem(
        "tsms_role"
    );

    selectedLoginRole =
        null;

    simulationPlans =
        [];

    simulationScenarios =
        [];

    const appSection =
        document.getElementById(
            "appSection"
        );

    const loginSection =
        document.getElementById(
            "loginSection"
        );

    const adminDashboard =
        document.getElementById(
            "adminDashboard"
        );

    const analystDashboard =
        document.getElementById(
            "analystDashboard"
        );

    if (appSection) {
        appSection.style.display =
            "none";
    }

    if (adminDashboard) {
        adminDashboard.style.display =
            "none";
    }

    if (analystDashboard) {
        analystDashboard.style.display =
            "none";
    }

    if (loginSection) {
        loginSection.style.display =
            "flex";
    }

    const currentUsername =
        document.getElementById(
            "currentUsername"
        );

    const currentRole =
        document.getElementById(
            "currentRole"
        );

    if (currentUsername) {
        currentUsername.textContent =
            "-";
    }

    if (currentRole) {
        currentRole.textContent =
            "-";
    }
};


// ======================================================
// SHOW APPLICATION
// ======================================================

function showApplication() {
    if (!getToken()) {
        logout();
        return;
    }

    const loginSection = document.getElementById("loginSection");
    const appSection = document.getElementById("appSection");
    const currentUsername = document.getElementById("currentUsername");
    const currentRole = document.getElementById("currentRole");

    if (loginSection) loginSection.style.display = "none";
    if (appSection) appSection.style.display = "block";

    if (currentUsername) {
        currentUsername.textContent = getStoredUsername() || "-";
    }

    if (currentRole) {
        currentRole.textContent = "";
        currentRole.style.display = "none";
    }

    // Keep these IDs because existing features reference them.
    // Both sections are now available to every logged-in user.
    for (const id of ["adminDashboard", "analystDashboard"]) {
        const section = document.getElementById(id);

        if (section) {
            section.style.display = "block";
        }
    }

    const optionalTools = document.getElementById("simpyTools");
    if (optionalTools && optionalTools.open) {
        loadSimulationData();
    }
}
// ======================================================
// TOGGLE TRAFFIC PLAN FIELDS
// ======================================================

window.toggleTrafficPlanFields =
function () {

    const modeElement =
        document.getElementById(
            "trafficPlanMode"
        );

    if (!modeElement) {
        return;
    }

    const mode =
        modeElement.value;

    const fixedFields =
        document.getElementById(
            "fixedPlanFields"
        );

    const adaptiveFields =
        document.getElementById(
            "adaptivePlanFields"
        );

    if (mode === "fixed") {

        if (fixedFields) {

            fixedFields.style.display =
                "block";
        }

        if (adaptiveFields) {

            adaptiveFields.style.display =
                "none";
        }
    }

    else {

        if (fixedFields) {

            fixedFields.style.display =
                "none";
        }

        if (adaptiveFields) {

            adaptiveFields.style.display =
                "block";
        }
    }
};


// ======================================================
// TOGGLE ML FIELDS
// ======================================================

window.toggleMLFields =
function () {

    const modeElement =
        document.getElementById(
            "mlRunType"
        );

    if (!modeElement) {
        return;
    }

    const mode =
        modeElement.value;

    const nsGreen =
        document.getElementById(
            "mlNsGreen"
        );

    const ewGreen =
        document.getElementById(
            "mlEwGreen"
        );

    const minGreen =
        document.getElementById(
            "mlMinGreen"
        );

    const maxGreen =
        document.getElementById(
            "mlMaxGreen"
        );

    const reviewInterval =
        document.getElementById(
            "mlReviewInterval"
        );

    const serviceTime =
        document.getElementById(
            "mlServiceTime"
        );

    const allRed =
        document.getElementById(
            "mlAllRed"
        );

    const fixedFields =
        document.getElementById(
            "mlFixedFields"
        );

    const adaptiveFields =
        document.getElementById(
            "mlAdaptiveFields"
        );

    if (mode === "adaptive") {

        if (nsGreen) {
            nsGreen.value = 0;
            nsGreen.disabled = true;
        }

        if (ewGreen) {
            ewGreen.value = 0;
            ewGreen.disabled = true;
        }

        if (minGreen) {

            minGreen.disabled =
                false;

            if (
                !Number(minGreen.value) ||
                Number(minGreen.value) <= 0
            ) {

                minGreen.value =
                    10;
            }
        }

        if (maxGreen) {

            maxGreen.disabled =
                false;

            if (
                !Number(maxGreen.value) ||
                Number(maxGreen.value) <= 0
            ) {

                maxGreen.value =
                    30;
            }
        }

        if (reviewInterval) {

            reviewInterval.disabled =
                false;

            if (
                !Number(
                    reviewInterval.value
                ) ||
                Number(
                    reviewInterval.value
                ) <= 0
            ) {

                reviewInterval.value =
                    5;
            }
        }

        if (serviceTime) {

            serviceTime.disabled =
                false;

            if (
                !Number(serviceTime.value) ||
                Number(serviceTime.value) <= 0
            ) {

                serviceTime.value =
                    2;
            }
        }

        if (allRed) {
            allRed.disabled = false;
        }

        if (fixedFields) {

            fixedFields.style.opacity =
                "0.55";
        }

        if (adaptiveFields) {

            adaptiveFields.style.opacity =
                "1";
        }
    }

    else {

        if (nsGreen) {
            nsGreen.disabled = false;
        }

        if (ewGreen) {
            ewGreen.disabled = false;
        }

        if (minGreen) {
            minGreen.value = 0;
            minGreen.disabled = true;
        }

        if (maxGreen) {
            maxGreen.value = 0;
            maxGreen.disabled = true;
        }

        if (reviewInterval) {
            reviewInterval.value = 0;
            reviewInterval.disabled = true;
        }

        if (serviceTime) {
            serviceTime.value = 0;
            serviceTime.disabled = true;
        }

        if (allRed) {
            allRed.disabled = false;
        }

        if (fixedFields) {

            fixedFields.style.opacity =
                "1";
        }

        if (adaptiveFields) {

            adaptiveFields.style.opacity =
                "0.55";
        }
    }
};


// ======================================================
// CREATE INTERSECTION
// ======================================================

window.createIntersection =
async function () {

    const resultBox =
        document.getElementById(
            "intersectionResult"
        );

    const data = {

        name:
            document.getElementById(
                "intersectionName"
            ).value,

        location:
            document.getElementById(
                "intersectionLocation"
            ).value,

        number_of_lanes:
            Number(
                document.getElementById(
                    "intersectionLanes"
                ).value
            ),

        description:
            document.getElementById(
                "intersectionDescription"
            ).value
    };

    resultBox.textContent =
        "Creating intersection...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/intersections`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(data)
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Intersection error:",
            error
        );

        resultBox.textContent =
            "Unable to create Intersection.";
    }
};


// ======================================================
// CREATE TRAFFIC SIGNAL PROGRAM
// ======================================================

window.createTrafficProgram =
async function () {

    const resultBox =
        document.getElementById(
            "programResult"
        );

    const data = {

        intersection_id:
            Number(
                document.getElementById(
                    "programIntersectionId"
                ).value
            ),

        name:
            document.getElementById(
                "programName"
            ).value,

        all_red:
            Number(
                document.getElementById(
                    "programAllRed"
                ).value
            ),

        phases: [
            {
                phase_name:
                    "North-South Green",

                green_direction:
                    "NS",

                green_time:
                    Number(
                        document.getElementById(
                            "nsGreen"
                        ).value
                    ),

                yellow_time:
                    Number(
                        document.getElementById(
                            "nsYellow"
                        ).value
                    ),

                red_time:
                    Number(
                        document.getElementById(
                            "nsRed"
                        ).value
                    )
            },

            {
                phase_name:
                    "East-West Green",

                green_direction:
                    "EW",

                green_time:
                    Number(
                        document.getElementById(
                            "ewGreen"
                        ).value
                    ),

                yellow_time:
                    Number(
                        document.getElementById(
                            "ewYellow"
                        ).value
                    ),

                red_time:
                    Number(
                        document.getElementById(
                            "ewRed"
                        ).value
                    )
            }
        ]
    };
    // ==================================================
    // VALIDATE ALL RED
    // ==================================================

    if (
        Number.isNaN(
            data.all_red
        ) ||
        data.all_red < 0
    ) {

        resultBox.textContent =
            "All Red Time must be zero or greater.";

        return;
    }

    resultBox.textContent =
        "Creating Traffic Signal Program...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/traffic-light-programs`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(data)
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Program error:",
            error
        );

        resultBox.textContent =
            "Unable to create Traffic Signal Program.";
    }
};


// ======================================================
// CREATE TRAFFIC PLAN
// ======================================================

window.createTrafficPlan =
async function () {

    const resultBox =
        document.getElementById(
            "trafficPlanResult"
        );

    const intersectionId =
        Number(
            document.getElementById(
                "trafficPlanIntersectionId"
            ).value
        );

    const mode =
        document.getElementById(
            "trafficPlanMode"
        ).value;

    if (!intersectionId) {

        resultBox.textContent =
            "Please enter a valid Intersection ID.";

        return;
    }

    const data = {

        name:
            document.getElementById(
                "trafficPlanName"
            ).value,

        description:
            document.getElementById(
                "trafficPlanDescription"
            ).value,

        intersection_id:
            intersectionId,

        mode:
            mode,

        program_id:
            null,

        options:
            {}
    };

    if (mode === "fixed") {

        const programId =
            document.getElementById(
                "trafficPlanProgramId"
            ).value;

        if (!programId) {

            resultBox.textContent =
                "Please enter a Traffic Signal Program ID.";

            return;
        }

        data.program_id =
            Number(programId);

        data.options =
            {};
    }

    else {

        const minGreen =
            Number(
                document.getElementById(
                    "planMinGreen"
                ).value
            );

        const maxGreen =
            Number(
                document.getElementById(
                    "planMaxGreen"
                ).value
            );

        const reviewInterval =
            Number(
                document.getElementById(
                    "planReviewInterval"
                ).value
            );

        const allRed =
            Number(
                document.getElementById(
                    "planAllRed"
                ).value
            );

        const serviceTime =
            Number(
                document.getElementById(
                    "planServiceTime"
                ).value
            );

        if (
            minGreen <= 0 ||
            maxGreen <= 0 ||
            reviewInterval <= 0 ||
            serviceTime <= 0 ||
            allRed < 0
        ) {

            resultBox.textContent =
                "Please enter valid adaptive plan values.";

            return;
        }

        if (
            minGreen >
            maxGreen
        ) {

            resultBox.textContent =
                "Minimum Green Time cannot be greater than Maximum Green Time.";

            return;
        }

        data.options = {

            min_green:
                minGreen,

            max_green:
                maxGreen,

            review_interval:
                reviewInterval,

            all_red:
                allRed,

            service_time:
                serviceTime
        };
    }

    resultBox.textContent =
        "Creating traffic plan...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/traffic-plans`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(data)
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Traffic Plan creation error:",
            error
        );

        resultBox.textContent =
            "Unable to create Traffic Plan.";
    }
};


// ======================================================
// CREATE SCENARIO
// ======================================================

window.createScenario =
async function () {

    const resultBox =
        document.getElementById(
            "scenarioResult"
        );

    const data = {

        name:
            document.getElementById(
                "scenarioName"
            ).value,

        description:
            document.getElementById(
                "scenarioDescription"
            ).value,

        duration:
            Number(
                document.getElementById(
                    "scenarioDuration"
                ).value
            ),

        baseline_inflow: {

            north:
                Number(
                    document.getElementById(
                        "scenarioNorth"
                    ).value
                ),

            south:
                Number(
                    document.getElementById(
                        "scenarioSouth"
                    ).value
                ),

            east:
                Number(
                    document.getElementById(
                        "scenarioEast"
                    ).value
                ),

            west:
                Number(
                    document.getElementById(
                        "scenarioWest"
                    ).value
                )
        },

      
    };


    // ==================================================
    // VALIDATE DURATION
    // ==================================================

    if (
        Number.isNaN(
            data.duration
        ) ||
        data.duration < 10
    ) {

        resultBox.textContent =
            "Scenario duration must be at least 10 seconds.";

        return;
    }


    resultBox.textContent =
        "Creating Scenario...";


    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/scenarios`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );


        const result =
            await readResponseData(
                response
            );


        displayResult(
            resultBox,
            result
        );
    }


    catch (error) {

        console.error(
            "Scenario error:",
            error
        );


        resultBox.textContent =
            "Unable to create Scenario.";
    }
};
// ======================================================
// CREATE ROAD CONNECTION
// ======================================================

window.createRoadConnection =
async function () {

    const resultBox =
        document.getElementById(
            "connectionResult"
        );

    const data = {

        from_intersection_id:
            Number(
                document.getElementById(
                    "connectionFrom"
                ).value
            ),

        to_intersection_id:
            Number(
                document.getElementById(
                    "connectionTo"
                ).value
            ),

        travel_time:
            Number(
                document.getElementById(
                    "connectionTravelTime"
                ).value
            ),

        distance:
            Number(
                document.getElementById(
                    "connectionDistance"
                ).value
            ),

        queue_length:
            Number(
                document.getElementById(
                    "connectionQueue"
                ).value
            ),

        average_delay:
            Number(
                document.getElementById(
                    "connectionDelay"
                ).value
            )
    };

    resultBox.textContent =
        "Creating Road Connection...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/network/connections`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(data)
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Road Connection error:",
            error
        );

        resultBox.textContent =
            "Unable to create Road Connection.";
    }
};
// ======================================================
// PB13 - MULTI-INTERSECTION NETWORK SIMULATION
// ======================================================

window.simulateNetwork =
async function () {

    const resultBox =
        document.getElementById(
            "networkSimulationResult"
        );

    if (!resultBox) {

        console.error(
            "Network Simulation result element was not found."
        );

        return;
    }

    resultBox.textContent =
        "Simulating road network...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/network/simulate`,
                {
                    method: "POST"
                }
            );

        const result =
            await readResponseData(
                response
            );

        if (!response.ok) {

            displayResult(
                resultBox,
                result
            );

            return;
        }

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Network Simulation error:",
            error
        );

        resultBox.textContent =
            "Unable to simulate the road network.";
    }
};
// ======================================================
// PB14 - DYNAMIC ROUTE OPTIMIZATION
// ======================================================

window.optimizeRoute =
async function () {

    const startInput =
        document.getElementById(
            "startIntersectionId"
        );

    const destinationInput =
        document.getElementById(
            "destinationIntersectionId"
        );

    const resultBox =
        document.getElementById(
            "routeResult"
        );

    if (
        !startInput ||
        !destinationInput ||
        !resultBox
    ) {

        console.error(
            "Route Optimization HTML fields were not found."
        );

        return;
    }


    const startIntersection =
        Number(
            startInput.value
        );

    const destinationIntersection =
        Number(
            destinationInput.value
        );


    // ==================================================
    // VALIDATION
    // ==================================================

    if (
        Number.isNaN(startIntersection) ||
        startIntersection <= 0
    ) {

        resultBox.textContent =
            "Please enter a valid Start Intersection ID.";

        return;
    }


    if (
        Number.isNaN(destinationIntersection) ||
        destinationIntersection <= 0
    ) {

        resultBox.textContent =
            "Please enter a valid Destination Intersection ID.";

        return;
    }


    if (
        startIntersection ===
        destinationIntersection
    ) {

        resultBox.textContent =
            "Start and destination intersections must be different.";

        return;
    }


    // ==================================================
    // REQUEST BODY
    // ==================================================

    const data = {

        start_intersection_id:
            startIntersection,

        destination_intersection_id:
            destinationIntersection
    };


    resultBox.textContent =
        "Finding the best route...";


    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/network/routes/optimize`,
                {
                    method:
                        "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );


        const result =
            await readResponseData(
                response
            );


        if (!response.ok) {

            displayResult(
                resultBox,
                result
            );

            return;
        }


        displayResult(
            resultBox,
            result
        );
    }


    catch (error) {

        console.error(
            "Route Optimization error:",
            error
        );

        resultBox.textContent =
            "Unable to optimize the route.";
    }
};
// ======================================================
// CREATE TRAFFIC INCIDENT
// ======================================================

window.createIncident =
async function () {

    const resultBox =
        document.getElementById(
            "incidentResult"
        );
    const roadSelect =
        document.getElementById("incidentConnectionId");

    const connectionId = Number(roadSelect.value);

    if (
        roadSelect.disabled ||
        !Number.isSafeInteger(connectionId) ||
        connectionId < 1
    ) {
        resultBox.textContent = "Select a road first.";
        return;
    }

    const data = {

    
        connection_id: connectionId,

        incident_type:
            document.getElementById(
                "incidentType"
            ).value,

        severity:
            Number(
                document.getElementById(
                    "incidentSeverity"
                ).value
            ),

        description:
            document.getElementById(
                "incidentDescription"
            ).value,

        active:
            true
    };

    resultBox.textContent =
        "Creating Traffic Incident...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/incidents/`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(data)
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Incident error:",
            error
        );

        resultBox.textContent =
            "Unable to create Incident.";
    }
};

window.deactivateIncident = async function () {
    const input = document.getElementById("deactivateIncidentId");
    const button = document.getElementById("deactivateIncidentButton");
    const output = document.getElementById("incidentDeactivateResult");

    const incidentId = Number(input.value);

    if (!Number.isSafeInteger(incidentId) || incidentId < 1) {
        output.textContent = "Enter a valid positive incident ID.";
        return;
    }

    if (button.disabled) return;

    button.disabled = true;
    output.textContent = `Deactivating incident ${incidentId}...`;

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/incidents/${incidentId}/deactivate`,
            { method: "PUT" }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        output.textContent = [
            `Incident: ${data.incident_id}`,
            `Active: ${data.active ? "Yes" : "No"}`,
            data.message,
            "",
            "Reroute a selected vehicle again to use the updated incident costs."
        ].join("\n");

    } catch (error) {
        output.textContent =
            "Could not deactivate incident: " + error.message;

    } finally {
        button.disabled = false;
    }
};

// ======================================================
// LOAD ANALYST DATA
// ======================================================

async function loadSimulationData() {

    try {

        const [
            plansResponse,
            scenariosResponse
        ] = await Promise.all(
            [
                authenticatedFetch(
                    `${API_BASE}/traffic-plans`
                ),

                authenticatedFetch(
                    `${API_BASE}/scenarios`
                )
            ]
        );

        const plansData =
            await readResponseData(
                plansResponse
            );

        const scenariosData =
            await readResponseData(
                scenariosResponse
            );

        if (!plansResponse.ok) {

            console.error(
                "Traffic Plans API error:",
                plansData
            );

            return;
        }

        if (!scenariosResponse.ok) {

            console.error(
                "Scenarios API error:",
                scenariosData
            );

            return;
        }

        simulationPlans =
            Array.isArray(plansData)
                ? plansData
                : [];

        simulationScenarios =
            Array.isArray(scenariosData)
                ? scenariosData
                : [];

        populateSimulationPlans();

        populateSimulationScenarios();

        // PB8
        populateEmergencyScenarios();

        populateComparisonPlans();

        populateComparisonScenarios();
    }

    catch (error) {

        console.error(
            "Unable to load simulation data:",
            error
        );
    }
}


// ======================================================
// POPULATE SIMULATION PLANS
// ======================================================

function populateSimulationPlans() {

    const select =
        document.getElementById(
            "simulationPlanId"
        );

    if (!select) {
        return;
    }

    select.innerHTML =
        `<option value="">
            Select Traffic Plan
        </option>`;

    simulationPlans.forEach(
        function (plan) {

            if (
                plan.intersection_id === null ||
                plan.intersection_id === undefined
            ) {
                return;
            }

            const option =
                document.createElement(
                    "option"
                );

            option.value =
                plan.id;

            const mode =
                String(
                    plan.mode || ""
                ).toUpperCase();

            option.textContent =
                `${plan.name} — ${mode} — Intersection ${plan.intersection_id}`;

            select.appendChild(
                option
            );
        }
    );

    updateSimulationPlanInfo();
}


// ======================================================
// POPULATE SIMULATION SCENARIOS
// ======================================================

function populateSimulationScenarios() {

    const select =
        document.getElementById(
            "simulationScenarioId"
        );

    if (!select) {
        return;
    }

    select.innerHTML =
        `<option value="">
            Select Scenario
        </option>`;

    simulationScenarios.forEach(
        function (scenario) {

            const option =
                document.createElement(
                    "option"
                );

            option.value =
                scenario.id;

            option.textContent =
                `${scenario.name} — ${scenario.duration}s`;

            select.appendChild(
                option
            );
        }
    );
}


// ======================================================
// PB8 - POPULATE EMERGENCY SCENARIOS
// ======================================================

function populateEmergencyScenarios() {

    const select =
        document.getElementById(
            "emergencyScenarioId"
        );

    if (!select) {
        return;
    }

    select.innerHTML =
        `<option value="">
            Select Scenario
        </option>`;

    simulationScenarios.forEach(
        function (scenario) {

            const option =
                document.createElement(
                    "option"
                );

            option.value =
                scenario.id;

            option.textContent =
                `${scenario.name} — ${scenario.duration}s`;

            select.appendChild(
                option
            );
        }
    );
}


// ======================================================
// UPDATE SIMULATION PLAN INFO
// ======================================================

window.updateSimulationPlanInfo =
function () {

    const planSelect =
        document.getElementById(
            "simulationPlanId"
        );

    const modeDisplay =
        document.getElementById(
            "simulationPlanMode"
        );

    const intersectionDisplay =
        document.getElementById(
            "simulationIntersectionDisplay"
        );

    const programDisplay =
        document.getElementById(
            "simulationProgramDisplay"
        );

    const logOptions =
        document.getElementById(
            "simulationLogOptions"
        );

    if (
        !planSelect ||
        !modeDisplay ||
        !intersectionDisplay ||
        !programDisplay
    ) {
        return;
    }

    const planId =
        Number(
            planSelect.value
        );

    const plan =
        simulationPlans.find(
            p =>
                Number(p.id) ===
                planId
        );

    if (!plan) {

        modeDisplay.textContent =
            "-";

        intersectionDisplay.textContent =
            "Select a Traffic Plan";

        programDisplay.textContent =
            "-";

        if (logOptions) {

            logOptions.style.display =
                "block";
        }

        return;
    }

    const mode =
        String(
            plan.mode || ""
        ).toLowerCase();

    modeDisplay.textContent =
        mode === "fixed"
            ? "Fixed"
            : mode === "adaptive"
                ? "Adaptive"
                : plan.mode;

    intersectionDisplay.textContent =
        `Intersection ${plan.intersection_id}`;

    if (
        mode === "fixed" &&
        plan.program_id
    ) {

        programDisplay.textContent =
            `Program ${plan.program_id}`;
    }

    else if (
        mode === "adaptive"
    ) {

        programDisplay.textContent =
            "Not used in adaptive mode";
    }

    else {

        programDisplay.textContent =
            "-";
    }

    if (logOptions) {

        logOptions.style.display =
            mode === "adaptive"
                ? "block"
                : "none";
    }
};


// ======================================================
// RUN SIMULATION
// ======================================================

window.runSimulation =
async function () {

    const planSelect =
        document.getElementById(
            "simulationPlanId"
        );

    const scenarioSelect =
        document.getElementById(
            "simulationScenarioId"
        );

    const logLimitSelect =
        document.getElementById(
            "simulationLogLimit"
        );

    const resultBox =
        document.getElementById(
            "simulationResult"
        );

    if (
        !planSelect ||
        !scenarioSelect ||
        !resultBox
    ) {
        return;
    }

    const planId =
        Number(
            planSelect.value
        );

    const scenarioId =
        Number(
            scenarioSelect.value
        );

    const logLimit =
        logLimitSelect
            ? logLimitSelect.value
            : "10";

    if (!planId) {

        resultBox.textContent =
            "Please select a Traffic Plan.";

        return;
    }

    if (!scenarioId) {

        resultBox.textContent =
            "Please select a Scenario.";

        return;
    }

    const selectedPlan =
        simulationPlans.find(
            plan =>
                Number(plan.id) ===
                planId
        );

    if (!selectedPlan) {

        resultBox.textContent =
            "The selected Traffic Plan could not be found.";

        return;
    }

    if (
        selectedPlan.intersection_id === null ||
        selectedPlan.intersection_id === undefined
    ) {

        resultBox.textContent =
            "This Traffic Plan has no intersection assigned.";

        return;
    }

    const mode =
        String(
            selectedPlan.mode || ""
        ).toLowerCase();

    if (
        mode === "fixed" &&
        !selectedPlan.program_id
    ) {

        resultBox.textContent =
            "The selected fixed Traffic Plan has no Traffic Signal Program assigned.";

        return;
    }

    resultBox.textContent =
        "Running simulation...";

    const url =
        `${API_BASE}/simulate/run-and-save` +
        `?plan_id=${planId}` +
        `&scenario_id=${scenarioId}` +
        `&log_limit=${encodeURIComponent(logLimit)}`;

    try {

        const response =
            await authenticatedFetch(
                url,
                {
                    method:
                        "POST"
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Simulation error:",
            error
        );

        resultBox.textContent =
            "Unable to run the simulation.";
    }
};


// ======================================================
// PB8 - CREATE EMERGENCY VEHICLE EVENT
// ======================================================

window.createEmergencyEvent =
async function () {

    const scenarioSelect =
        document.getElementById(
            "emergencyScenarioId"
        );

    const vehicleTypeSelect =
        document.getElementById(
            "emergencyVehicleType"
        );

    const directionSelect =
        document.getElementById(
            "emergencyDirection"
        );

    const startInput =
        document.getElementById(
            "emergencyStartTime"
        );

    const endInput =
        document.getElementById(
            "emergencyEndTime"
        );

  

    const resultBox =
        document.getElementById(
            "emergencyEventResult"
        );

    if (
        !scenarioSelect ||
        !vehicleTypeSelect ||
        !directionSelect ||
        !startInput ||
        !endInput ||
        !resultBox
    ) {

        console.error(
            "Emergency Vehicle Prioritization HTML fields were not found."
        );

        return;
    }

    const scenarioId =
        Number(
            scenarioSelect.value
        );

    const vehicleType =
        vehicleTypeSelect.value;

    const direction =
        directionSelect.value;

    const startTime =
        Number(
            startInput.value
        );

    const endTime =
        Number(
            endInput.value
        );

    

    if (!scenarioId) {

        resultBox.textContent =
            "Please select a Scenario.";

        return;
    }

    const selectedScenario =
        simulationScenarios.find(
            scenario =>
                Number(scenario.id) ===
                scenarioId
        );

    if (!selectedScenario) {

        resultBox.textContent =
            "The selected Scenario could not be found.";

        return;
    }

    if (
        direction !== "NS" &&
        direction !== "EW"
    ) {

        resultBox.textContent =
            "Priority Direction must be NS or EW.";

        return;
    }

    if (
        Number.isNaN(startTime) ||
        startTime < 0
    ) {

        resultBox.textContent =
            "Please enter a valid Emergency Start Time.";

        return;
    }

    if (
        Number.isNaN(endTime) ||
        endTime <= startTime
    ) {

        resultBox.textContent =
            "Emergency End Time must be greater than Start Time.";

        return;
    }

    const scenarioDuration =
        Number(
            selectedScenario.duration
        );

    if (
        scenarioDuration > 0 &&
        endTime > scenarioDuration
    ) {

        resultBox.textContent =
            `Emergency End Time cannot exceed the selected Scenario duration (${scenarioDuration} seconds).`;

        return;
    }

    

    // IMPORTANT:
    // "type" intentionally contains the word "emergency"
    // because adaptive_ml_engine.py detects emergency events
    // from this field.
    //
    // The specific vehicle type is stored in meta.
    const data = {

        scenario_id:
            scenarioId,

        type:
            "emergency vehicle",

        start_time:
            startTime,

        end_time:
            endTime,

        direction:
            direction,

        intensity:
            1,

        meta: {

            vehicle_type:
                vehicleType,

            priority:
                true
        }
    };

    resultBox.textContent =
        "Creating emergency vehicle event...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/events`,
                {
                    method:
                        "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );

        const result =
            await readResponseData(
                response
            );

        if (!response.ok) {

            displayResult(
                resultBox,
                result
            );

            return;
        }

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Emergency event error:",
            error
        );

        resultBox.textContent =
            "Unable to create the emergency vehicle event.";
    }
};

// ======================================================
// PB17 - EMERGENCY GREEN WAVE COORDINATION
// ======================================================

window.simulateGreenWave =
async function () {

    const vehicleTypeElement =
        document.getElementById(
            "greenWaveVehicleType"
        );

    const startInput =
        document.getElementById(
            "greenWaveStartIntersection"
        );

    const destinationInput =
        document.getElementById(
            "greenWaveDestinationIntersection"
        );

    const planIdsInput =
        document.getElementById(
            "greenWavePlanIds"
        );

    const directionsInput =
        document.getElementById(
            "greenWaveRouteDirections"
        );

    const priorityDurationInput =
        document.getElementById(
            "greenWavePriorityDuration"
        );

    const resultBox =
        document.getElementById(
            "greenWaveResult"
        );

    if (
        !vehicleTypeElement ||
        !startInput ||
        !destinationInput ||
        !planIdsInput ||
        !directionsInput ||
        !priorityDurationInput ||
        !resultBox
    ) {

        console.error(
            "Emergency Green Wave HTML fields were not found."
        );

        return;
    }

    const emergencyVehicleType =
        vehicleTypeElement.value;

    const startIntersection =
        Number(
            startInput.value
        );

    const destinationIntersection =
        Number(
            destinationInput.value
        );

    const planIdsText =
        planIdsInput.value.trim();

    const directionsText =
        directionsInput.value.trim();

    const priorityDuration =
        Number(
            priorityDurationInput.value
        );

    if (
        Number.isNaN(
            startIntersection
        ) ||
        startIntersection <= 0
    ) {

        resultBox.textContent =
            "Please enter a valid Start Intersection ID.";

        return;
    }

    if (
        Number.isNaN(
            destinationIntersection
        ) ||
        destinationIntersection <= 0
    ) {

        resultBox.textContent =
            "Please enter a valid Destination Intersection ID.";

        return;
    }

    if (
        startIntersection ===
        destinationIntersection
    ) {

        resultBox.textContent =
            "Start and destination intersections must be different.";

        return;
    }

    if (!planIdsText) {

        resultBox.textContent =
            "Please enter the fixed Traffic Plan IDs.";

        return;
    }

    const trafficPlanIds =
        planIdsText
            .split(",")
            .map(
                value =>
                    Number(
                        value.trim()
                    )
            );

    if (
        trafficPlanIds.some(
            value =>
                Number.isNaN(value) ||
                value <= 0
        )
    ) {

        resultBox.textContent =
            "Please enter valid Traffic Plan IDs separated by commas.";

        return;
    }

    if (!directionsText) {

        resultBox.textContent =
            "Please enter the route directions.";

        return;
    }

    const routeDirections =
        directionsText
            .split(",")
            .map(
                value =>
                    value
                        .trim()
                        .toUpperCase()
            );

    if (
        routeDirections.some(
            direction =>
                direction !== "NS" &&
                direction !== "EW"
        )
    ) {

        resultBox.textContent =
            "Route Directions must contain only NS or EW.";

        return;
    }

    if (
        Number.isNaN(
            priorityDuration
        ) ||
        priorityDuration <= 0
    ) {

        resultBox.textContent =
            "Priority Duration must be greater than zero.";

        return;
    }

    const data = {

        emergency_vehicle_type:
            emergencyVehicleType,

        start_intersection_id:
            startIntersection,

        destination_intersection_id:
            destinationIntersection,

        traffic_plan_ids:
            trafficPlanIds,

        route_directions:
            routeDirections,

        priority_duration:
            priorityDuration
    };

    resultBox.textContent =
        "Finding the best emergency route and simulating the green wave...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/emergency/green-wave`,
                {
                    method:
                        "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );

        const result =
            await readResponseData(
                response
            );

        if (!response.ok) {

            displayResult(
                resultBox,
                result
            );

            return;
        }

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Emergency Green Wave error:",
            error
        );

        resultBox.textContent =
            "Unable to simulate the Emergency Green Wave.";
    }
};
// ======================================================
// POPULATE COMPARISON PLANS
// ======================================================

function populateComparisonPlans() {

    const select =
        document.getElementById(
            "comparePlanIds"
        );

    if (!select) {
        return;
    }

    select.innerHTML =
        "";

    simulationPlans.forEach(
        function (plan) {

            if (
                plan.intersection_id === null ||
                plan.intersection_id === undefined
            ) {
                return;
            }

            const option =
                document.createElement(
                    "option"
                );

            option.value =
                plan.id;

            const mode =
                String(
                    plan.mode || ""
                ).toUpperCase();

            option.textContent =
                `${plan.name} — ${mode} — Intersection ${plan.intersection_id}`;

            select.appendChild(
                option
            );
        }
    );

    updateComparisonInfo();
}


// ======================================================
// POPULATE COMPARISON SCENARIOS
// ======================================================

function populateComparisonScenarios() {

    const select =
        document.getElementById(
            "compareScenarioId"
        );

    if (!select) {
        return;
    }

    select.innerHTML =
        `<option value="">
            Select Scenario
        </option>`;

    simulationScenarios.forEach(
        function (scenario) {

            const option =
                document.createElement(
                    "option"
                );

            option.value =
                scenario.id;

            option.textContent =
                `${scenario.name} — ${scenario.duration}s`;

            select.appendChild(
                option
            );
        }
    );
}


// ======================================================
// UPDATE COMPARISON INFO
// ======================================================

window.updateComparisonInfo =
function () {

    const planSelect =
        document.getElementById(
            "comparePlanIds"
        );

    const intersectionDisplay =
        document.getElementById(
            "comparisonIntersectionDisplay"
        );

    const selectedCountDisplay =
        document.getElementById(
            "comparisonSelectedCount"
        );

    if (
        !planSelect ||
        !intersectionDisplay ||
        !selectedCountDisplay
    ) {
        return;
    }

    const selectedIds =
        Array.from(
            planSelect.selectedOptions
        ).map(
            option =>
                Number(
                    option.value
                )
        );

    selectedCountDisplay.textContent =
        String(
            selectedIds.length
        );

    if (
        selectedIds.length ===
        0
    ) {

        intersectionDisplay.textContent =
            "Select at least two plans";

        return;
    }

    const selectedPlans =
        simulationPlans.filter(
            plan =>
                selectedIds.includes(
                    Number(plan.id)
                )
        );

    const intersectionIds =
        [
            ...new Set(
                selectedPlans
                    .map(
                        plan =>
                            Number(
                                plan.intersection_id
                            )
                    )
                    .filter(
                        id =>
                            !Number.isNaN(id) &&
                            id > 0
                    )
            )
        ];

    if (
        intersectionIds.length ===
        0
    ) {

        intersectionDisplay.textContent =
            "No intersections found";
    }

    else if (
        intersectionIds.length ===
        1
    ) {

        intersectionDisplay.textContent =
            `Intersection ${intersectionIds[0]}`;
    }

    else {

        intersectionDisplay.textContent =
            `Intersections ${intersectionIds.join(", ")}`;
    }
};


// ======================================================
// COMPARE TRAFFIC PLANS
// ======================================================

window.comparePlans =
async function () {

    const planSelect =
        document.getElementById(
            "comparePlanIds"
        );

    const scenarioSelect =
        document.getElementById(
            "compareScenarioId"
        );

    const resultBox =
        document.getElementById(
            "comparisonResult"
        );

    if (
        !planSelect ||
        !scenarioSelect ||
        !resultBox
    ) {
        return;
    }

    const scenarioId =
        Number(
            scenarioSelect.value
        );

    const planIds =
        Array.from(
            planSelect.selectedOptions
        )
        .map(
            option =>
                Number(
                    option.value
                )
        )
        .filter(
            id =>
                !Number.isNaN(id)
        );

    if (!scenarioId) {

        resultBox.textContent =
            "Please select a Scenario.";

        return;
    }

    if (
        planIds.length <
        2
    ) {

        resultBox.textContent =
            "Please select at least two Traffic Plans.";

        return;
    }

    const selectedPlans =
        simulationPlans.filter(
            plan =>
                planIds.includes(
                    Number(plan.id)
                )
        );

    if (
        selectedPlans.length !==
        planIds.length
    ) {

        resultBox.textContent =
            "One or more selected Traffic Plans could not be found.";

        return;
    }

    // ==================================================
    // DIFFERENT INTERSECTIONS ARE ALLOWED
    // ==================================================

    for (
        const plan
        of selectedPlans
    ) {

        if (
            plan.intersection_id === null ||
            plan.intersection_id === undefined
        ) {

            resultBox.textContent =
                `Traffic Plan ${plan.id} has no intersection assigned.`;

            return;
        }
    }

    const delayWeight =
        Number(
            document.getElementById(
                "compareDelayWeight"
            ).value
        );

    const queueWeight =
        Number(
            document.getElementById(
                "compareQueueWeight"
            ).value
        );

    const throughputWeight =
        Number(
            document.getElementById(
                "compareThroughputWeight"
            ).value
        );

    if (
        Number.isNaN(delayWeight) ||
        Number.isNaN(queueWeight) ||
        Number.isNaN(throughputWeight)
    ) {

        resultBox.textContent =
            "Please enter valid comparison weights.";

        return;
    }

    if (
        delayWeight < 0 ||
        queueWeight < 0 ||
        throughputWeight < 0
    ) {

        resultBox.textContent =
            "Comparison weights cannot be negative.";

        return;
    }

    const saveResults =
        document.getElementById(
            "compareSaveResults"
        );

    const data = {

        scenario_id:
            scenarioId,

        plan_ids:
            planIds,

        w_delay:
            delayWeight,

        w_queue:
            queueWeight,

        w_throughput:
            throughputWeight,

        save_results:
            saveResults
                ? saveResults.checked
                : true
    };

    resultBox.textContent =
        "Comparing Traffic Plans...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/analysis/compare-plans`,
                {
                    method:
                        "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );

        const result =
            await readResponseData(
                response
            );

        displayResult(
            resultBox,
            result
        );
    }

    catch (error) {

        console.error(
            "Traffic Plan comparison error:",
            error
        );

        resultBox.textContent =
            "Unable to compare Traffic Plans.";
    }
};


// ======================================================
// ML DELAY PREDICTION
// ======================================================

window.predictDelay =
async function () {

    const modeElement =
        document.getElementById(
            "mlRunType"
        );

    const resultBox =
        document.getElementById(
            "mlResult"
        );

    if (
        !modeElement ||
        !resultBox
    ) {
        return;
    }

    const mode =
        modeElement.value;

    const data = {

        run_type:
            mode,

        duration:
            Number(
                document.getElementById(
                    "mlDuration"
                ).value
            ),

        north:
            Number(
                document.getElementById(
                    "mlNorth"
                ).value
            ),

        south:
            Number(
                document.getElementById(
                    "mlSouth"
                ).value
            ),

        east:
            Number(
                document.getElementById(
                    "mlEast"
                ).value
            ),

        west:
            Number(
                document.getElementById(
                    "mlWest"
                ).value
            ),

        all_red:
            Number(
                document.getElementById(
                    "mlAllRed"
                ).value
            )
    };

    if (
        mode ===
        "adaptive"
    ) {

        // Adaptive mode does not use fixed green values.
        data.ns_green =
            0;

        data.ew_green =
            0;

        data.min_green =
            Number(
                document.getElementById(
                    "mlMinGreen"
                ).value
            );

        data.max_green =
            Number(
                document.getElementById(
                    "mlMaxGreen"
                ).value
            );

        data.review_interval =
            Number(
                document.getElementById(
                    "mlReviewInterval"
                ).value
            );

        data.service_time =
            Number(
                document.getElementById(
                    "mlServiceTime"
                ).value
            );
    }

    else {

        data.ns_green =
            Number(
                document.getElementById(
                    "mlNsGreen"
                ).value
            );

        data.ew_green =
            Number(
                document.getElementById(
                    "mlEwGreen"
                ).value
            );

        data.min_green =
            0;

        data.max_green =
            0;

        data.review_interval =
            0;

        data.service_time =
            0;
    }
    const limits = {
        mlDuration: [600, 600],
        mlNorth: [0.05, 0.35],
        mlSouth: [0.05, 0.35],
        mlEast: [0.05, 0.25],
        mlWest: [0.05, 0.25],
        mlAllRed: [2, 4]
    };

    if (mode === "fixed") {
        limits.mlNsGreen = [15, 50];
        limits.mlEwGreen = [10, 40];
    } else if (mode === "adaptive") {
        limits.mlMinGreen = [8, 15];
        limits.mlMaxGreen = [30, 70];
        limits.mlReviewInterval = [5, 15];
        limits.mlServiceTime = [1.5, 2.5];
    } else {
        resultBox.textContent = "Select Fixed or Adaptive.";
        return;
    }

    const labels = {
        mlDuration: "Duration (seconds)",
        mlNorth: "North flow (vehicles/second)",
        mlSouth: "South flow (vehicles/second)",
        mlEast: "East flow (vehicles/second)",
        mlWest: "West flow (vehicles/second)",
        mlAllRed: "All-red time (seconds)",
        mlNsGreen: "NS green (seconds)",
        mlEwGreen: "EW green (seconds)",
        mlMinGreen: "Minimum green (seconds)",
        mlMaxGreen: "Maximum green (seconds)",
        mlReviewInterval: "Review interval (seconds)",
        mlServiceTime: "Service time (seconds/vehicle)"
    };

    for (const [id, [minimum, maximum]] of Object.entries(limits)) {
        const element = document.getElementById(id);
        const raw = element?.value.trim() ?? "";
        const value = Number(raw);

        if (
            raw === "" ||
            !Number.isFinite(value) ||
            value < minimum ||
            value > maximum
        ) {
            resultBox.textContent =
                minimum === maximum
                    ? `${labels[id]} must be ${minimum}.`
                    : `${labels[id]} must be between ${minimum} and ${maximum}.`;

            element?.focus();
            return;
        }
    }

    resultBox.textContent =
        "Calculating ML prediction...";

    try {

        const response =
            await authenticatedFetch(
                `${API_BASE}/ml/predict-delay`,
                {
                    method:
                        "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            data
                        )
                }
            );

        const result =
            await readResponseData(
                response
            );
        if (!response.ok) {
            throw new Error(
                typeof result.detail === "string"
                    ? result.detail
                    : JSON.stringify(result)
            );
        }

        const prediction = result.prediction;

        resultBox.textContent = [
            "Custom simulator prediction (SimPy)",
            "",
            "Predicted average queue wait for served vehicles:",
            `Random Forest: ${prediction.random_forest_predicted_delay} seconds`,
            `Gradient Boosting: ${prediction.gradient_boosting_predicted_delay} seconds`,
            "",
            "These are estimates, not observed SUMO measurements."
        ].join("\n");
        
    }

    catch (error) {

        console.error(
            "ML prediction error:",
            error
        );
        resultBox.textContent =
            "Unable to calculate the ML prediction: " + error.message;
        
    }
};





// ======================================================
// PAGE INITIALIZATION
// ======================================================

window.addEventListener(
    "DOMContentLoaded",
    function () {

        // ==================================================
        // TRAFFIC PLAN INITIAL MODE
        // ==================================================

        const trafficPlanMode =
            document.getElementById(
                "trafficPlanMode"
            );

        if (trafficPlanMode) {

            toggleTrafficPlanFields();
        }


        // ==================================================
        // ML INITIAL MODE
        // ==================================================

        const mlRunType =
            document.getElementById(
                "mlRunType"
            );

        if (mlRunType) {

            toggleMLFields();
        }


        // ==================================================
        // DEFAULT SIMULATION LOG LIMIT
        // ==================================================

        const simulationLogLimit =
            document.getElementById(
                "simulationLogLimit"
            );

        if (simulationLogLimit) {

            simulationLogLimit.value =
                simulationLogLimit.value ||
                "10";
        }


        // ==================================================
        // CLOSE LOGIN MODAL BY CLICKING OUTSIDE
        // ==================================================

        const loginModal =
            document.getElementById(
                "loginModal"
            );

        if (loginModal) {

            loginModal.addEventListener(
                "click",
                function (event) {

                    if (
                        event.target ===
                        loginModal
                    ) {

                        closeLoginModal();
                    }
                }
            );
        }


        // ==================================================
        // ENTER KEY LOGIN
        // ==================================================

        const passwordInput =
            document.getElementById(
                "loginPassword"
            );

        if (passwordInput) {

            passwordInput.addEventListener(
                "keydown",
                function (event) {

                    if (
                        event.key ===
                        "Enter"
                    ) {

                        login();
                    }
                }
            );
        }


        // ==================================================
        // RESTORE LOGIN SESSION
        // ==================================================

        if (
            getToken() &&
            getStoredUsername()
        ) {

            showApplication();
        }

        else {

            const loginSection =
                document.getElementById(
                    "loginSection"
                );

            const appSection =
                document.getElementById(
                    "appSection"
                );

            if (loginSection) {

                loginSection.style.display =
                    "flex";
            }

            if (appSection) {

                appSection.style.display =
                    "none";
            }
        }
    }
);
// ======================================================
// SUMO - LIVE CITY SIMULATION
// ======================================================

let sumoPollingTimer = null;
let sumoStatusRequestPending = false;
let sumoActionPending = false;


// ======================================================
// DISPLAY SUMO MESSAGE
// ======================================================

function showSumoMessage(message) {
    const resultBox = document.getElementById("sumoResult");

    if (resultBox) {
        resultBox.textContent =
            typeof message === "string"
                ? message
                : JSON.stringify(message, null, 2);
    }
}


// ======================================================
// UPDATE SUMO DASHBOARD
// ======================================================

function updateSumoDashboard(data) {
    const simulation = data.simulation || {};
    const status = data.status || "unknown";

    const statusElement = document.getElementById("sumoStatus");
    const timeElement = document.getElementById("sumoTime");
    const vehiclesElement = document.getElementById("sumoVehicles");
    const waitingElement = document.getElementById("sumoWaiting");
    const arrivedElement = document.getElementById("sumoArrived");
    const previousStatus = statusElement
        ? statusElement.textContent
        : null;
    

    if (statusElement) {
        statusElement.textContent = status;
    }

    if (timeElement) {
        timeElement.textContent = simulation.time ?? 0;
    }

    if (vehiclesElement) {
        vehiclesElement.textContent = simulation.vehicles_on_road ?? 0;
    }

    if (waitingElement) {
        waitingElement.textContent = simulation.waiting_vehicles ?? 0;
    }

    if (arrivedElement) {
        arrivedElement.textContent = simulation.total_arrived ?? 0;
    }

    const startButton = document.getElementById("sumoStartBtn");
    const pauseButton = document.getElementById("sumoPauseBtn");
    const resumeButton = document.getElementById("sumoResumeBtn");
    const stopButton = document.getElementById("sumoStopBtn");

    const active = ["starting", "running", "paused"].includes(status);

    if (startButton) {
        startButton.disabled = sumoActionPending || active;
    }

    if (pauseButton) {
        pauseButton.disabled = sumoActionPending || status !== "running";
    }

    if (resumeButton) {
        resumeButton.disabled = sumoActionPending || status !== "paused";
    }

    if (stopButton) {
        stopButton.disabled = sumoActionPending || !active;
    }
    if (data.error) {
        showSumoMessage("SUMO error: " + data.error);
    } else if (
        status === "completed" &&
        previousStatus !== "completed"
    ) {
        showSumoMessage(
            `Simulation completed at ${simulation.time ?? 0} seconds. ` +
            "Final performance measurements remain available."
        );
    }


    }


window.refreshSumoPerformance = async function () {
    const resultBox = document.getElementById(
        "sumoPerformanceResult"
    );

    if (!resultBox) {
        return;
    }

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/performance`
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data?.detail === "string"
                    ? data.detail
                    : "Unable to retrieve SUMO performance."
            );
        }

        resultBox.textContent = [
            `Status: ${data.simulation_status}`,
            `Controller: ${data.control_mode}`,
            `Simulation time: ${data.simulation_time} seconds`,
            `Vehicles arrived: ${data.total_arrived}`,
            "",
            `Total sampled stopped-vehicle time: ${data.total_waiting_time} vehicle-seconds`,
            `Mean network queue: ${data.average_queue_length} stopped vehicles`,
            "",
            `Accumulated time loss of vehicles active at the last sample: ${data.current_vehicle_time_loss} vehicle-seconds`,
            "",
            `Samples: ${data.samples}`,
            `Sampled simulation time: ${data.sampled_simulation_seconds} seconds`
        ].join("\n");

    } catch (error) {
        console.error("SUMO performance error:", error);
        resultBox.textContent =
            `Unable to load performance: ${error.message}`;
    }
};




// ======================================================
// GET LIVE SUMO STATUS
// ======================================================

window.getSumoStatus = async function () {
    if (sumoStatusRequestPending) {
        return;
    }

    const analystDashboard = document.getElementById("analystDashboard");

    if (
        !getToken() ||
        !analystDashboard ||
        analystDashboard.style.display === "none"
    ) {
        return;
    }

    sumoStatusRequestPending = true;

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/status`
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : "Unable to retrieve SUMO status."
            );
        }

        updateSumoDashboard(data);
        await refreshSumoPerformance();
        // Refresh adaptive decisions every five status requests.
        window.sumoAdaptiveRefreshCounter =
            (window.sumoAdaptiveRefreshCounter || 0) + 1;

        if (window.sumoAdaptiveRefreshCounter % 5 === 0) {
            refreshSumoAdaptive();
        }

    } catch (error) {
        console.error("SUMO status error:", error);
        showSumoMessage(error.message);

    } finally {
        sumoStatusRequestPending = false;
    }
};


// ======================================================
// SEND SUMO CONTROL COMMAND
// ======================================================

async function sendSumoCommand(action) {
    if (sumoActionPending) {
        return;
    }

    sumoActionPending = true;

    showSumoMessage(
        "Executing SUMO command: " + action + "..."
    );

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/${action}`,
            {
                method: "POST"
            }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        showSumoMessage(data);
        return data;

    } catch (error) {
        console.error(`SUMO ${action} error:`, error);

        showSumoMessage(
            "SUMO command failed: " + error.message
        );

    } finally {
        sumoActionPending = false;
        await getSumoStatus();
    }
}


// ======================================================
// START SUMO
// ======================================================

window.startSumo = async function () {

    const mode = document.getElementById("sumoControllerMode")?.value || "fixed";

    const scenario = document.getElementById("sumoTrafficScenario")?.value || "medium";

    if (sumoActionPending) {
        return;
    }

    sumoActionPending = true;

    showSumoMessage(
        `Starting SUMO with controller: ${mode}, scenario: ${scenario}...`
    );

    try {

        const response = await authenticatedFetch(
            `${API_BASE}/sumo/start?mode=${encodeURIComponent(mode)}&scenario=${encodeURIComponent(scenario)}`,
            {
                method: "POST"
            }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        showSumoMessage(data);

        startSumoPolling();

    } catch (error) {

        console.error("SUMO start error:", error);

        showSumoMessage(
            "SUMO start failed: " + error.message
        );

    } finally {

        sumoActionPending = false;

        await getSumoStatus();
    }
};

// ======================================================
// SUMO VEHICLE REROUTING
// ======================================================

function setSumoRoutingBusy(busy) {
    const select = document.getElementById("sumoRerouteVehicle");

    document.getElementById("sumoRefreshVehiclesButton").disabled = busy;
    select.disabled = busy;

    document.getElementById("sumoRerouteButton").disabled =
        busy || !select.value;
}

window.refreshSumoVehicles = async function () {
    if (sumoActionPending) return;

    const select = document.getElementById("sumoRerouteVehicle");
    const output = document.getElementById("sumoRerouteResult");
    const previousSelection = select.value;

    sumoActionPending = true;
    setSumoRoutingBusy(true);
    output.textContent = "Loading active vehicles...";

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/vehicles`
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        select.replaceChildren(
            new Option("Select a vehicle", "")
        );

        const vehicles = data.vehicles.filter(vehicle => {
            const route = vehicle.route || [];
            const edge = vehicle.current_edge || "";

            return (
                edge &&
                !edge.startsWith(":") &&
                route.length > 0 &&
                edge !== route[route.length - 1]
            );
        });

        for (const vehicle of vehicles) {
            select.add(new Option(
                `Vehicle ${vehicle.vehicle_id} — ${vehicle.current_edge}`,
                String(vehicle.vehicle_id)
            ));
        }

        if (vehicles.some(
            vehicle => String(vehicle.vehicle_id) === previousSelection
        )) {
            select.value = previousSelection;
        }

        select.onchange = function () {
            setSumoRoutingBusy(sumoActionPending);
        };

        output.textContent = vehicles.length
            ? `${vehicles.length} eligible vehicles at simulation time ${data.simulation_time}.`
            : "No eligible vehicles. Advance the simulation, pause, and refresh.";

    } catch (error) {
        select.replaceChildren(
            new Option("Refresh vehicles first", "")
        );

        output.textContent = "Could not load vehicles: " + error.message;

    } finally {
        sumoActionPending = false;
        setSumoRoutingBusy(false);
    }
};

window.rerouteSelectedSumoVehicle = async function () {
    if (sumoActionPending) return;

    const vehicleId = document.getElementById(
        "sumoRerouteVehicle"
    ).value;

    if (!vehicleId) return;

    const output = document.getElementById("sumoRerouteResult");

    sumoActionPending = true;
    setSumoRoutingBusy(true);
    output.textContent = `Rerouting vehicle ${vehicleId}...`;

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/vehicles/${encodeURIComponent(vehicleId)}/reroute`,
            { method: "POST" }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        output.textContent = [
            `Vehicle: ${data.vehicle_id}`,
            `Route changed: ${data.route_changed ? "Yes" : "No"}`,
            `Destination preserved: ${data.destination_preserved ? "Yes" : "No"}`,
            `Route matches request: ${data.route_matches_request ? "Yes" : "No"}`,
            "",
            `Before: ${data.original_remaining_route.join(" → ")}`,
            `After: ${data.remaining_route.join(" → ")}`,
            "",
            `Original estimated cost: ${data.original_remaining_cost}`,
            `Assigned estimated cost: ${data.assigned_remaining_cost}`,
            `Estimated cost saving: ${data.estimated_cost_saving}`,
            "",
            "Costs are routing estimates, not measured journey-time savings."
        ].join("\n");

    } catch (error) {
        output.textContent = "Rerouting failed: " + error.message;

    } finally {
        sumoActionPending = false;
        setSumoRoutingBusy(false);
    }
};
// ======================================================
// PAUSE SUMO
// ======================================================

window.pauseSumo = async function () {
    await sendSumoCommand("pause");
};


// ======================================================
// RESUME SUMO
// ======================================================

window.resumeSumo = async function () {
    await sendSumoCommand("resume");
};


// ======================================================
// STOP SUMO
// ======================================================

window.stopSumo = async function () {
    await sendSumoCommand("stop");
};


// ======================================================
// START LIVE STATUS UPDATES
// ======================================================

function startSumoPolling() {
    if (sumoPollingTimer !== null) {
        return;
    }

    getSumoStatus();

    sumoPollingTimer = setInterval(
        getSumoStatus,
        1000
    );
}


// ======================================================
// STOP LIVE STATUS UPDATES
// ======================================================

function stopSumoPolling() {
    if (sumoPollingTimer !== null) {
        clearInterval(sumoPollingTimer);
        sumoPollingTimer = null;
    }
}


// ======================================================
// INITIALIZE SUMO DASHBOARD
// ======================================================

function initializeSumoDashboard() {
    startSumoPolling();
}

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        initializeSumoDashboard
    );
} else {
    initializeSumoDashboard();
}

window.addEventListener("pagehide", function () {
    stopSumoPolling();
});

window.applySumoFixedPlan = async function () {
    const intersection = document.getElementById("sumoIntersection").value;

    const green0 = Number(
        document.getElementById("sumoGreen0").value
    );

    const green2 = Number(
        document.getElementById("sumoGreen2").value
    );

    const resultBox = document.getElementById("sumoFixedPlanResult");
    const applyButton = document.getElementById("sumoApplyFixedBtn");

    if (
        !Number.isInteger(green0) ||
        !Number.isInteger(green2) ||
        green0 < 5 ||
        green0 > 120 ||
        green2 < 5 ||
        green2 > 120
    ) {
        resultBox.textContent =
            "Green durations must be whole numbers between 5 and 120 seconds.";
        return;
    }

    applyButton.disabled = true;
    resultBox.textContent = "Submitting fixed plan...";

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/traffic-lights/${encodeURIComponent(intersection)}/fixed-plan`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    green_phase_0: green0,
                    green_phase_2: green2
                })
            }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data.detail || data)
            );
        }

        if (data.command_id == null) {
            throw new Error("Server did not return a command ID.");
        }

        resultBox.textContent =
            `Command ${data.command_id}: queued. Waiting for SUMO...`;

        for (let attempt = 0; attempt < 10; attempt++) {
            await new Promise(resolve => setTimeout(resolve, 500));

            const statusResponse = await authenticatedFetch(
                `${API_BASE}/sumo/commands/${data.command_id}`
            );

            const status = await readResponseData(statusResponse);

            if (!statusResponse.ok) {
                throw new Error(
                    typeof status.detail === "string"
                        ? status.detail
                        : "Could not retrieve command status."
                );
            }

            if (status.status === "applied") {
                resultBox.textContent =
                    `Fixed plan applied successfully!\n` +
                    `Intersection: ${intersection}\n` +
                    `First green: ${green0}s\n` +
                    `Second green: ${green2}s`;
                return;
            }

            if (status.status === "failed") {
                throw new Error(
                    status.error || "Fixed plan failed."
                );
            }
        }

        resultBox.textContent =
            `Command ${data.command_id} is still queued. ` +
            `Check its status in Swagger.`;

    } catch (error) {
        resultBox.textContent = `Error: ${error.message}`;

    } finally {
        applyButton.disabled = false;
    }
};
// ======================================================
// SUMO ADAPTIVE TRAFFIC LIGHT CONTROL
// ======================================================

// Five intersections supported by the adaptive controller.
const sumoAdaptiveIntersections = [
    "A1",
    "B0",
    "B1",
    "B2",
    "C1"
];

let sumoAdaptiveRequestPending = false;
let sumoAdaptiveActionPending = false;


// ======================================================
// REFRESH ADAPTIVE STATUS
// ======================================================

window.refreshSumoAdaptive = async function () {

    if (sumoAdaptiveRequestPending) {
        return;
    }

    const dashboard =
        document.getElementById("analystDashboard");

    if (
        !getToken() ||
        !dashboard ||
        dashboard.style.display === "none"
    ) {
        return;
    }

    sumoAdaptiveRequestPending = true;

    const modeElement =
        document.getElementById("sumoAdaptiveMode");

    const timeElement =
        document.getElementById("sumoAdaptiveTime");

    const tableBody =
        document.getElementById("sumoAdaptiveTableBody");

    const resultBox =
        document.getElementById("sumoAdaptiveResult");

    try {

        const response = await authenticatedFetch(
            `${API_BASE}/sumo/adaptive/status`
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : "Unable to retrieve adaptive status."
            );
        }

        const enabled = Boolean(data.adaptive_enabled);

        if (modeElement) {
            modeElement.textContent =
                enabled
                    ? "Adaptive Enabled"
                    : "Adaptive Disabled";
        }

        const enableButton =
            document.getElementById("sumoEnableAdaptiveBtn");

        const disableButton =
            document.getElementById("sumoDisableAdaptiveBtn");

        if (enableButton) {
            enableButton.disabled =
                enabled || sumoAdaptiveActionPending;
        }

        if (disableButton) {
            disableButton.disabled =
                !enabled || sumoAdaptiveActionPending;
        }

        const decisions = data.latest_decision || {};

        const latestDecision = sumoAdaptiveIntersections
            .map(id => decisions[id])
            .find(decision => decision != null);

        if (timeElement) {
            timeElement.textContent = latestDecision
                ? `${latestDecision.simulation_time} seconds`
                : "No decision yet";
        }

        if (!tableBody) {
            return;
        }

        tableBody.replaceChildren();

        for (const intersectionId of sumoAdaptiveIntersections) {

            const decision = decisions[intersectionId];

            const row = document.createElement("tr");

            let values;

            if (decision) {

                
                let verification;

                if (decision.status === "pending") {
                    verification = "Pending";
                } else if (decision.verified === true) {
                    verification = "Verified";
                } else if (decision.verified === false) {
                    verification = "Mismatch";
                } else {
                    verification = "Not checked";
                }


                values = [
                    intersectionId,
                    decision.phase_0_waiting,
                    decision.phase_2_waiting,
                    decision.green_0,
                    decision.green_2,
                    verification
                ];

            } else {

                values = [
                    intersectionId,
                    "-",
                    "-",
                    "-",
                    "-",
                    "No decision"
                ];
            }

            for (const value of values) {

                const cell = document.createElement("td");

                cell.textContent = String(value);

                cell.style.padding = "10px";
                cell.style.borderBottom = "1px solid #ddd";

                row.appendChild(cell);
            }

            tableBody.appendChild(row);
        }

    } catch (error) {

        console.error("Adaptive status error:", error);

        if (resultBox) {
            resultBox.textContent =
                "Adaptive status error: " + error.message;
        }

    } finally {

        sumoAdaptiveRequestPending = false;
    }
};


// ======================================================
// ENABLE ADAPTIVE CONTROL
// ======================================================

window.enableSumoAdaptive = async function () {

    await changeSumoAdaptiveMode(true);
};


// ======================================================
// DISABLE ADAPTIVE CONTROL
// ======================================================

window.disableSumoAdaptive = async function () {

    await changeSumoAdaptiveMode(false);
};


// ======================================================
// CHANGE ADAPTIVE MODE
// ======================================================

async function changeSumoAdaptiveMode(enable) {

    if (sumoAdaptiveActionPending) {
        return;
    }

    sumoAdaptiveActionPending = true;

    const resultBox =
        document.getElementById("sumoAdaptiveResult");

    const enableButton =
        document.getElementById("sumoEnableAdaptiveBtn");

    const disableButton =
        document.getElementById("sumoDisableAdaptiveBtn");

    if (enableButton) {
        enableButton.disabled = true;
    }

    if (disableButton) {
        disableButton.disabled = true;
    }

    if (resultBox) {
        resultBox.textContent = enable
            ? "Enabling adaptive control..."
            : "Disabling adaptive control...";
    }

    try {

        const action = enable ? "enable" : "disable";

        const response = await authenticatedFetch(
            `${API_BASE}/sumo/adaptive/${action}`,
            {
                method: "POST"
            }
        );

        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data)
            );
        }

        if (resultBox) {
            resultBox.textContent = enable
                ? "Adaptive traffic-light control enabled."
                : "Adaptive control disabled. Existing signal timings remain until changed.";
        }

    } catch (error) {

        console.error("Adaptive control error:", error);

        if (resultBox) {
            resultBox.textContent =
                "Adaptive control error: " + error.message;
        }

    } finally {

        sumoAdaptiveActionPending = false;

        await refreshSumoAdaptive();
    }
}
window.loadSavedSumoResults = async function () {
    const button = document.getElementById(
        "sumoSavedResultsButton"
    );
    const message = document.getElementById(
        "sumoSavedResultsMessage"
    );
    const body = document.getElementById(
        "sumoSavedResultsBody"
    );

    if (!button || !message || !body || button.disabled) {
        return;
    }

    button.disabled = true;
    message.textContent = "Loading saved SUMO results...";
    body.replaceChildren();

    try {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/results/summary`
        );
        const data = await readResponseData(response);

        if (!response.ok) {
            throw new Error(
                typeof data?.detail === "string"
                    ? data.detail
                    : "Unable to load saved results."
            );
        }

        if (!Array.isArray(data.results)) {
            throw new Error("Unexpected results format.");
        }

        const controllerNames = {
            fixed: "Fixed",
            adaptive: "Adaptive V2",
            adaptive_v3: "Adaptive V3"
        };

        const formatMean = value =>
            typeof value === "number" && Number.isFinite(value)
                ? value.toFixed(3)
                : "N/A";

        let available = 0;

        for (const result of data.results) {
            const row = document.createElement("tr");

            const values = [
                result.scenario,
                controllerNames[result.control_mode]
                    || result.control_mode
            ];

            if (result.status === "available") {
                available += 1;

                values.push(
                    result.completed_trips,
                    result.unfinished_trips,
                    result.vaporized_trips,
                    formatMean(result.mean_trip_duration_seconds),
                    formatMean(result.mean_waiting_seconds),
                    formatMean(result.mean_time_loss_seconds)
                );
            }

            for (const value of values) {
                const cell = document.createElement("td");
                cell.textContent = String(value);
                cell.style.padding = "10px";
                cell.style.borderBottom = "1px solid #ddd";
                row.appendChild(cell);
            }

            if (result.status !== "available") {
                const cell = document.createElement("td");
                cell.colSpan = 6;
                cell.textContent =
                    `${result.status}: ${result.error || "Unavailable"}`;
                row.appendChild(cell);
            }

            body.appendChild(row);
        }

        message.textContent =
            `Loaded ${available} of ${data.results.length} saved runs.`;

    } catch (error) {
        message.textContent =
            `Unable to load results: ${error.message}`;
    } finally {
        button.disabled = false;
    }
};


window.runSumoEmergencyAction = async function (action) {
    if (window.sumoEmergencyActionPending) {
        return;
    }

    window.sumoEmergencyActionPending = true;

    const buttons = document.querySelectorAll(
        ".sumo-emergency-action"
    );
    const resultBox = document.getElementById(
        "sumoEmergencyActionResult"
    );

    buttons.forEach(button => {
        button.disabled = true;
    });

    try {
        await action();
    } catch (error) {
        if (resultBox) {
            resultBox.textContent = error.message;
        }
    } finally {
        window.sumoEmergencyActionPending = false;

        buttons.forEach(button => {
            button.disabled = false;
        });
    }
};


window.readSumoEmergencyResponse = async function (response) {
    const data = await readResponseData(response);

    if (!response.ok) {
        throw new Error(
            typeof data?.detail === "string"
                ? data.detail
                : "The emergency request failed."
        );
    }

    return data;
};
function emergencyNumber(value, unit = "") {
    return typeof value === "number" && Number.isFinite(value)
        ? `${Math.round(value * 10) / 10}${unit}`
        : "—";
}

function emergencyMode(enabled, coordinated) {
    return !enabled
        ? "Disabled"
        : coordinated ? "Coordinated" : "Sequential";
}

function formatEmergencyEvent(event) {
    const number = emergencyNumber;
    const status = (event.status || "unknown").replace(/_/g, " ");

    if (event.error) {
        return `${event.traffic_light_id} — ${status}: ${event.error}`;
    }

    const preparation = [];

    if (event.coordination_activated_at != null) {
        preparation.push(
            `Coordination activated: ${
                number(event.coordination_activated_at, " s")
            }`
        );
    }

    if (event.competing_remaining_before != null) {
        preparation.push(
            `Competing green: ${
                number(event.competing_remaining_before)
            } → ${
                number(event.competing_remaining_after, " s")
            }; yellow: ${
                number(event.yellow_duration_seconds, " s")
            }`
        );
    }

    if (!preparation.length) {
        preparation.push(
            event.green_started_at != null
                ? "Required movement already green at activation"
                : "Awaiting priority activation"
        );
    }

    // Only describe an extension as added after green activation.
    const extension = event.green_started_at != null
        ? `+${number(event.priority_duration, " s")}`
        : "not yet applied";

    const beforeRecovery =
        event.scheduled_green_end_before_recovery;

    const greenEnding = beforeRecovery != null
        ? `${number(beforeRecovery)} → ${
            number(event.scheduled_green_end, " s")
        }`
        : number(event.scheduled_green_end, " s");

    return [
        `${event.traffic_light_id} — ${status} | ${
            event.downstream ? "Downstream coordination" : "Local request"
        }`,
        `Requested: ${number(event.requested_at, " s")} | Distance: ${
            number(event.distance_at_request_m, " m")
        }`,
        preparation.join(" | "),
        `Priority green activated: ${
            number(event.green_started_at, " s")
        } | Extension: ${extension}`,
        `Vehicle cleared: ${
            number(event.vehicle_cleared_at, " s")
        } | Unused extension removed: ${
            number(event.extension_removed_seconds, " s")
        }`,
        `Scheduled green ending: ${greenEnding}`
    ].join("\n");
}

window.fetchSumoEmergencyStatus = async function () {
    const response = await authenticatedFetch(
        `${API_BASE}/sumo/priority/automatic/status`
    );

    const data = await readSumoEmergencyResponse(response);
    const resultBox = document.getElementById(
        "sumoEmergencyStatusResult"
    );

    if (!resultBox) return;

    const events = Array.isArray(data.events) ? data.events : [];

    const heading =
        `Mode: ${emergencyMode(
            data.enabled,
            data.coordination_requested
        )} | Trigger: ${
            emergencyNumber(data.trigger_distance_m, " m")
        } | Extension setting: ${
            emergencyNumber(data.extension_seconds, " s")
        }`;

    resultBox.textContent = heading + "\n\n" + (
        events.length
            ? events.map(formatEmergencyEvent).join("\n\n")
            : "No priority events yet."
    );
};

window.refreshSumoEmergencyStatus = async function () {
    await runSumoEmergencyAction(async () => {
        await fetchSumoEmergencyStatus();
    });
};

window.applySumoEmergencyMode = async function () {
    await runSumoEmergencyAction(async () => {
        const mode = document.getElementById(
            "sumoEmergencyMode"
        ).value;

        const params = new URLSearchParams({
            enabled: String(mode !== "disabled"),
            early_green: String(mode !== "disabled"),
            coordinated: String(mode === "coordinated")
        });

        const response = await authenticatedFetch(
            `${API_BASE}/sumo/priority/automatic?${params}`,
            { method: "POST" }
        );

        await readSumoEmergencyResponse(response);

        document.getElementById(
            "sumoEmergencyActionResult"
        ).textContent = [
            "Priority settings applied.",
            `Mode: ${
                mode === "disabled" ? "Disabled"
                    : mode === "coordinated"
                        ? "Coordinated" : "Sequential"
            }`,
            `Early green: ${mode !== "disabled" ? "Enabled" : "Disabled"}`
        ].join("\n");

        await fetchSumoEmergencyStatus();
    });
};

window.insertSumoEmergencyVehicle = async function () {
    await runSumoEmergencyAction(async () => {
        const response = await authenticatedFetch(
            `${API_BASE}/sumo/emergency/test-vehicle`,
            { method: "POST" }
        );

        const data = await readSumoEmergencyResponse(response);

        document.getElementById(
            "sumoEmergencyActionResult"
        ).textContent = [
            `Status: ${(data.status || "unknown").replace(/_/g, " ")}`,
            `Vehicle: ${data.vehicle_id || "—"}`,
            `Requested at: ${emergencyNumber(data.requested_at, " s")}`,
            `Mode: ${emergencyMode(
                data.signal_priority_enabled,
                data.coordination_requested
            )}`,
            `Route: ${
                Array.isArray(data.route) ? data.route.join(" → ") : "—"
            }`
        ].join("\n");

        await fetchSumoEmergencyStatus();
    });
};

// Load optional database configuration only when its section is opened.
window.addEventListener("DOMContentLoaded", function () {
    const tools = document.getElementById("simpyTools");
    if (tools) {
        tools.addEventListener("toggle", function () {
            if (tools.open && getToken()) {
                loadSimulationData();
            }
        });
    }
});

window.loadIncidentRoads = async function () {
    const select = document.getElementById("incidentConnectionId");
    const message = document.getElementById("incidentRoadsMessage");
    const previousValue = select.value;

    select.disabled = true;
    message.textContent = "Loading road connections...";

    try {
        const responses = await Promise.all([
            authenticatedFetch(`${API_BASE}/intersections`),
            authenticatedFetch(`${API_BASE}/network/connections`)
        ]);

        const [intersections, connections] = await Promise.all(
            responses.map(response => readResponseData(response))
        );

        if (
            responses.some(response => !response.ok) ||
            !Array.isArray(intersections) ||
            !Array.isArray(connections)
        ) {
            throw new Error("Unable to retrieve road connections.");
        }

        const names = new Map(
            intersections.map(item => [Number(item.id), item.name])
        );

        const roads = connections.map(connection => {
            const from = names.get(Number(connection.from_intersection_id));
            const to = names.get(Number(connection.to_intersection_id));

            if (!from || !to) {
                throw new Error(
                    `Missing intersection for connection ${connection.id}.`
                );
            }

            return {
                id: String(connection.id),
                label: `${from} → ${to}`
            };
        }).sort((a, b) => a.label.localeCompare(b.label));

        select.replaceChildren(new Option("Select a road", ""));

        for (const road of roads) {
            select.add(new Option(road.label, road.id));
        }

        if (roads.some(road => road.id === previousValue)) {
            select.value = previousValue;
        }

        message.textContent = roads.length
            ? `${roads.length} registered directed roads available.`
            : "No road connections are registered yet.";
    } catch (error) {
        select.replaceChildren(
            new Option("Unable to load roads—click Refresh Road List", "")
        );
        message.textContent = error.message;
    } finally {
        select.disabled = false;
    }
};