from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.recording import RecordingListResponse
from app.services.recording_service import get_recordings, export_recordings_json
from app.services.project_service import get_project_by_id
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/recordings", tags=["recordings"])


def _ensure_project_owner(db, project_id, current_user):
    project = get_project_by_id(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return project


@router.get("", response_model=RecordingListResponse)
def list_recordings(
    project_id: int,
    start_time: Optional[str] = Query(None, description="ISO format datetime, e.g. 2024-01-01T00:00:00"),
    end_time: Optional[str] = Query(None, description="ISO format datetime"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)

    start_dt = None
    end_dt = None
    if start_time:
        start_dt = datetime.fromisoformat(start_time)
    if end_time:
        end_dt = datetime.fromisoformat(end_time)

    total, items = get_recordings(
        db,
        project_slug=project.slug,
        start_time=start_dt,
        end_time=end_dt,
        skip=skip,
        limit=limit,
    )
    return {"total": total, "items": items}


@router.get("/export")
def export_recordings(
    project_id: int,
    start_time: Optional[str] = Query(None),
    end_time: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)

    start_dt = None
    end_dt = None
    if start_time:
        start_dt = datetime.fromisoformat(start_time)
    if end_time:
        end_dt = datetime.fromisoformat(end_time)

    data = export_recordings_json(
        db,
        project_slug=project.slug,
        start_time=start_dt,
        end_time=end_dt,
    )
    return JSONResponse(content={"count": len(data), "data": data})
