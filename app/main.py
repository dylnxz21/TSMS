from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.db import engine, Base

# import models so tables are created
from app.models import intersection
from app.models import traffic_light_program
from app.models import traffic_plan
from app.models import road_connection
from app.models import incident

# import routers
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
from app.routes.signals import router as signals_router
from app.routes.green_wave import router as green_wave_router

app = FastAPI(title="TSMS Backend")

Base.metadata.create_all(bind=engine)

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
app.include_router(signals_router)
app.include_router(green_wave_router)