from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Instance, User
from app.schemas import (
    InstanceCreate,
    InstanceOut,
    InstancePage,
    InstanceUpdate,
    Region,
    Status,
)

router = APIRouter(prefix="/instances", tags=["instances"])


def _get_owned_instance(db: Session, instance_id: int, user: User) -> Instance:
    """Fetch an instance the caller may access.

    Non-owners get 404 (not 403) so IDs of other users' instances are not revealed.
    Admins can access every instance.
    """
    instance = db.get(Instance, instance_id)
    if instance is None or (user.role != "admin" and instance.owner_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Instance not found")
    return instance


def _label_conflict() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "You already have an instance with this label")


@router.post("", response_model=InstanceOut, status_code=status.HTTP_201_CREATED)
def create_instance(
    body: InstanceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    instance = Instance(**body.model_dump(), owner_id=user.id, status="running")
    db.add(instance)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _label_conflict()
    return instance


@router.get("", response_model=InstancePage)
def list_instances(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Status | None = Query(None, alias="status"),
    region: Region | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(Instance)
    if user.role != "admin":
        query = query.where(Instance.owner_id == user.id)
    if status_filter:
        query = query.where(Instance.status == status_filter)
    if region:
        query = query.where(Instance.region == region)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Instance.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return InstancePage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{instance_id}", response_model=InstanceOut)
def get_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _get_owned_instance(db, instance_id, user)


@router.patch("/{instance_id}", response_model=InstanceOut)
def rename_instance(
    instance_id: int,
    body: InstanceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    instance = _get_owned_instance(db, instance_id, user)
    instance.label = body.label
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _label_conflict()
    return instance


@router.delete("/{instance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    instance = _get_owned_instance(db, instance_id, user)
    db.delete(instance)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Power actions: each is only valid from certain states.
_TRANSITIONS = {
    "boot": ("offline", "running"),
    "shutdown": ("running", "offline"),
    "reboot": ("running", "running"),
}


@router.post("/{instance_id}/{action}", response_model=InstanceOut)
def power_action(
    instance_id: int,
    action: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if action not in _TRANSITIONS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown action")
    instance = _get_owned_instance(db, instance_id, user)
    required, new_status = _TRANSITIONS[action]
    if instance.status != required:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cannot {action} an instance that is {instance.status}",
        )
    instance.status = new_status
    db.commit()
    return instance
