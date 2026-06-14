from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.incident import Incident
from app.models.road_connection import RoadConnection
from app.schemas.incident import IncidentCreate, IncidentOut

router = APIRouter(prefix="/incidents", tags=["Incident Management"])


def calculate_impact(severity: int):
    if severity == 1:
        return 10.0, 5.0
    elif severity == 2:
        return 25.0, 15.0
    elif severity == 3:
        return 50.0, 30.0
    else:
        return 0.0, 0.0


@router.post("/", response_model=IncidentOut)
def create_incident(incident: IncidentCreate, db: Session = Depends(get_db)):
    connection = db.query(RoadConnection).filter(
        RoadConnection.id == incident.connection_id
    ).first()

    if not connection:
        raise HTTPException(status_code=404, detail="Road connection not found")

    delay_impact, queue_impact = calculate_impact(incident.severity)

    new_incident = Incident(
        connection_id=incident.connection_id,
        incident_type=incident.incident_type,
        severity=incident.severity,
        description=incident.description,
        active=incident.active,
        delay_impact=delay_impact,
        queue_impact=queue_impact
    )

    if incident.active:
        connection.average_delay += delay_impact
        connection.queue_length += queue_impact

    db.add(new_incident)
    db.commit()
    db.refresh(new_incident)

    return new_incident


@router.get("/", response_model=list[IncidentOut])
def get_incidents(db: Session = Depends(get_db)):
    return db.query(Incident).all()


@router.put("/{incident_id}/deactivate")
def deactivate_incident(incident_id: int, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()

    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    if incident.active:
        connection = db.query(RoadConnection).filter(
            RoadConnection.id == incident.connection_id
        ).first()

        if connection:
            connection.average_delay = max(0, connection.average_delay - incident.delay_impact)
            connection.queue_length = max(0, connection.queue_length - incident.queue_impact)

        incident.active = False

    db.commit()

    return {
        "message": "Incident deactivated and traffic impact removed",
        "incident_id": incident_id
    }