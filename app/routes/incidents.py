from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.incident import Incident
from app.models.road_connection import RoadConnection
from app.schemas.incident import IncidentCreate, IncidentOut
from app.services.auth_dependencies import (
    get_current_user,
    require_administrator
)

router = APIRouter(
    prefix="/incidents",
    tags=["Incident Management"]
)


def calculate_impact(severity: int):
    if severity < 1 or severity > 5:
        raise HTTPException(
            status_code=400,
            detail="Severity must be between 1 and 5"
        )

    delay_impact = severity * 10.0
    queue_impact = severity * 5.0

    return delay_impact, queue_impact


@router.post(
    "/",
    response_model=IncidentOut,
    dependencies=[Depends(require_administrator)]
)
def create_incident(
    incident: IncidentCreate,
    db: Session = Depends(get_db)
):
    connection = (
        db.query(RoadConnection)
        .filter(RoadConnection.id == incident.connection_id)
        .first()
    )

    if not connection:
        raise HTTPException(
            status_code=404,
            detail="Road connection not found"
        )

    delay_impact, queue_impact = calculate_impact(
        incident.severity
    )

    new_incident = Incident(
        connection_id=incident.connection_id,
        incident_type=incident.incident_type,
        severity=incident.severity,
        description=incident.description,
        active=incident.active,
        delay_impact=delay_impact,
        queue_impact=queue_impact
    )

    # Apply incident impact to the road connection
    if incident.active:
        connection.average_delay += delay_impact
        connection.queue_length += queue_impact

    db.add(new_incident)
    db.commit()
    db.refresh(new_incident)

    return new_incident


@router.get(
    "/",
    response_model=list[IncidentOut],
    dependencies=[Depends(get_current_user)]
)
def get_incidents(
    db: Session = Depends(get_db)
):
    return db.query(Incident).all()


@router.put(
    "/{incident_id}/deactivate",
    dependencies=[Depends(require_administrator)]
)
def deactivate_incident(
    incident_id: int,
    db: Session = Depends(get_db)
):
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .first()
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    if incident.active:
        connection = (
            db.query(RoadConnection)
            .filter(
                RoadConnection.id == incident.connection_id
            )
            .first()
        )

        if connection:
            connection.average_delay = max(
                0,
                connection.average_delay - incident.delay_impact
            )

            connection.queue_length = max(
                0,
                connection.queue_length - incident.queue_impact
            )

        incident.active = False

    db.commit()

    return {
        "message": "Incident deactivated and traffic impact removed",
        "incident_id": incident_id,
        "active": incident.active
    }