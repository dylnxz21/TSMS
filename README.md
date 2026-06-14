# Traffic Simulation and Management System (TSMS)

## Overview

The Traffic Simulation and Management System (TSMS) is a software engineering project designed to simulate, analyze, and optimize urban traffic flow. The platform provides intelligent traffic management capabilities through simulation, adaptive control, route optimization, emergency vehicle prioritization, and machine learning-based traffic analysis.

The project was developed using FastAPI, PostgreSQL/SQLite, and a web-based frontend dashboard following the Agile Scrum methodology.

---

## Main Features

### Core Features

* Intersection Management
* Traffic Signal Program Management
* Scenario Management
* Traffic Simulation Engine
* Performance Metrics Calculation
* Scenario Comparison

### Advanced Features

* Adaptive Signal Control
* Emergency Vehicle Prioritization
* Machine Learning Delay Prediction
* Multi-Intersection Network Simulation
* Dynamic Route Optimization (Dijkstra Algorithm)
* Incident Management
* Signal Optimization Engine
* Emergency Green Wave Coordination

### Frontend Dashboard

* Scenario Creation
* Simulation Execution
* Machine Learning Delay Prediction
* Road Network Management
* Route Optimization
* Incident Management
* Signal Optimization
* Emergency Green Wave Operations

---

## Technologies Used

### Backend

* Python
* FastAPI
* Uvicorn
* SQLAlchemy

### Database

* PostgreSQL
* SQLite

### Frontend

* HTML
* CSS
* JavaScript

### Development Tools

* Git
* GitHub
* Swagger UI
* Postman
* draw.io

### Methodology

* Agile Scrum

---

## Project Structure

```text
TSMS
│
├── app/
│   ├── routers/
│   ├── services/
│   ├── models/
│   ├── schemas/
│   ├── database/
│   └── main.py
│
├── static/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── requirements.txt
├── README.md
└── .gitignore
```

---

## Installation

### Clone Repository

```bash
git clone https://github.com/YOUR_USERNAME/TSMS.git
cd TSMS
```

### Create Virtual Environment

```bash
python -m venv venv
```

### Activate Virtual Environment

Windows:

```bash
venv\Scripts\activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Database Configuration

Create a `.env` file:

```env
DATABASE_URL=sqlite:///./tsms.db
```

or

```env
DATABASE_URL=postgresql://username:password@localhost/database_name
```

---

## Run Application

```bash
python -m uvicorn app.main:app --reload
```

Application:

```text
http://127.0.0.1:8000
```

Swagger Documentation:

```text
http://127.0.0.1:8000/docs
```

Frontend Dashboard:

```text
http://127.0.0.1:8000
```

---

## Testing

The system was tested using:

* Unit Testing
* Integration Testing
* End-to-End Testing
* Swagger UI
* Postman

Testing covered:

* Traffic Simulation
* Adaptive Signal Control
* Route Optimization
* Incident Management
* Signal Optimization
* Emergency Green Wave
* Machine Learning Prediction

---

## Future Improvements

* Real-time traffic sensor integration
* Cloud deployment
* Advanced machine learning models
* GPS-based emergency vehicle tracking
* Smart-city integration
* Real-time traffic visualization

---

## Authors

* Shami Robin Dylan
* Ishimwe Belise
* Namuyiga Nelly Noelina

University of Messina

Software Engineering Project
