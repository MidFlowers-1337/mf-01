import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.recording import Recording
from app.schemas.recording import RecordingResponse


def _summarize_headers(headers: Dict[str, str]) -> str:
    safe_headers = {}
    sensitive_keys = {"authorization", "cookie", "set-cookie", "x-api-key", "token"}
    for key, value in headers.items():
        if key.lower() in sensitive_keys:
            safe_headers[key] = "[REDACTED]"
        else:
            safe_headers[key] = value[:100] if len(value) > 100 else value
    return json.dumps(safe_headers, ensure_ascii=False)[:500]


def _summarize_query_params(query_params: Dict[str, str]) -> str:
    if not query_params:
        return ""
    result = {}
    for key, value in query_params.items():
        str_val = str(value)
        result[key] = str_val[:100] if len(str_val) > 100 else str_val
    return json.dumps(result, ensure_ascii=False)[:500]


def _summarize_response_body(body: Any) -> str:
    if body is None:
        return ""
    try:
        body_str = json.dumps(body, ensure_ascii=False)
        if len(body_str) > 500:
            return body_str[:497] + "..."
        return body_str
    except Exception:
        return str(body)[:500]


def create_recording(
    db: Session,
    project_slug: str,
    method: str,
    path: str,
    query_params: Dict[str, str],
    headers: Dict[str, str],
    status_code: int,
    response_body: Any,
    duration_ms: int,
) -> Recording:
    recording = Recording(
        project_slug=project_slug,
        method=method,
        path=path,
        query_params=_summarize_query_params(query_params),
        headers_summary=_summarize_headers(headers),
        status_code=status_code,
        response_body_summary=_summarize_response_body(response_body),
        duration_ms=duration_ms,
        created_at=datetime.utcnow(),
    )
    db.add(recording)
    db.commit()
    db.refresh(recording)
    return recording


def get_recordings(
    db: Session,
    project_slug: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
) -> tuple[int, List[Recording]]:
    query = db.query(Recording)

    if project_slug:
        query = query.filter(Recording.project_slug == project_slug)
    if start_time:
        query = query.filter(Recording.created_at >= start_time)
    if end_time:
        query = query.filter(Recording.created_at <= end_time)

    total = query.count()
    items = query.order_by(Recording.created_at.desc()).offset(skip).limit(limit).all()
    return total, items


def export_recordings_json(
    db: Session,
    project_slug: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    total, items = get_recordings(
        db=db,
        project_slug=project_slug,
        start_time=start_time,
        end_time=end_time,
        skip=0,
        limit=10000,
    )
    return [
        {
            "id": r.id,
            "project_slug": r.project_slug,
            "method": r.method,
            "path": r.path,
            "query_params": r.query_params,
            "headers_summary": r.headers_summary,
            "status_code": r.status_code,
            "response_body_summary": r.response_body_summary,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in items
    ]
