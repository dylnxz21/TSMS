from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.intersection import Intersection
from app.schemas.intersection import IntersectionCreate, IntersectionRead
from app.services.deps import get_db
from app.services.auth_dependencies import (
    get_current_user,
    require_administrator
)

router = APIRouter(prefix="/intersections", tags=["Intersections"])


@router.post(
    "",
    response_model=IntersectionRead,
    dependencies=[Depends(require_administrator)]
)
def create_intersection(
    payload: IntersectionCreate,
    db: Session = Depends(get_db)
):
    item = Intersection(**payload.model_dump())

    db.add(item)
    db.commit()
    db.refresh(item)

    return item


@router.get(
    "",
    response_model=list[IntersectionRead],
    dependencies=[Depends(get_current_user)]
)
def list_intersections(
    db: Session = Depends(get_db)
):
    return (
        db.query(Intersection)
        .order_by(Intersection.id.desc())
        .all()
    )


@router.get(
    "/{intersection_id}",
    response_model=IntersectionRead,
    dependencies=[Depends(get_current_user)]
)
def get_intersection(
    intersection_id: int,
    db: Session = Depends(get_db)
):
    item = (
        db.query(Intersection)
        .filter(Intersection.id == intersection_id)
        .first()
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Intersection not found"
        )

    return item


@router.delete(
    "/{intersection_id}",
    dependencies=[Depends(require_administrator)]
)
def delete_intersection(
    intersection_id: int,
    db: Session = Depends(get_db)
):
    item = (
        db.query(Intersection)
        .filter(Intersection.id == intersection_id)
        .first()
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Intersection not found"
        )

    db.delete(item)
    db.commit()

    return {
        "deleted": True,
        "id": intersection_id
    }