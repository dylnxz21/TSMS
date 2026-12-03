from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.db import engine, Base, SessionLocal

# Import models so tables are created
from app.models import intersection
from app.models import traffic_light_program
from app.models import traffic_plan
from app.models import road_connection
from app.models import incident
from app.models import user

# Import model classes for database overview
from app.models.intersection import Intersection
from app.models.road_connection import RoadConnection
from app.models.incident import Incident
from app.models.user import User

# Import routers
from app.routes.intersections import router as intersections_router
from app.routes.traffic_light_programs import router as tlp_router
from app.routes.traffic_plans import router as plans_router
from app.routes.scenarios import router as scenarios_router
from app.routes.simulate import router as simulate_router
from app.routes.simulation_results import router as sim_results_router
from app.routes.analysis import router as analysis_router
from app.routes.prediction import router as prediction_router
from app.routes.events import router as events_router
from app.routes.ml_prediction import router as ml_prediction_router
from app.routes.network import router as network_router
from app.routes.incidents import router as incidents_router
from app.routes.green_wave import router as green_wave_router
from app.routes.auth import router as auth_router
from app.routes import sumo_routes

app = FastAPI(title="TSMS Backend")

# Create database tables
Base.metadata.create_all(bind=engine)

# Serve frontend static files
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def frontend():
    return FileResponse("static/index.html")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/db-test")
def db_test():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    return {"db": "connected"}


@app.get("/database/overview")
def database_overview():
    db = SessionLocal()

    try:
        return {
            "database_status": "connected",
            "stored_data": {
                "intersections": db.query(Intersection).count(),
                "road_connections": db.query(RoadConnection).count(),
                "incidents": db.query(Incident).count(),
                "users": db.query(User).count()
            }
        }

    finally:
        db.close()


# Register routers
app.include_router(auth_router)

app.include_router(intersections_router)
app.include_router(tlp_router)
app.include_router(plans_router)
app.include_router(scenarios_router)
app.include_router(simulate_router)
app.include_router(sim_results_router)
app.include_router(analysis_router)
app.include_router(prediction_router)
app.include_router(events_router)
app.include_router(ml_prediction_router)
app.include_router(network_router)
app.include_router(incidents_router)
app.include_router(green_wave_router)
app.include_router(sumo_routes.router)