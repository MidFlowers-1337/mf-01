from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class RecordingResponse(BaseModel):
    id: int
    project_slug: str
    method: str
    path: str
    query_params: Optional[str] = None
    headers_summary: Optional[str] = None
    status_code: int
    response_body_summary: Optional[str] = None
    duration_ms: int
    created_at: datetime

    class Config:
        from_attributes = True


class RecordingListResponse(BaseModel):
    total: int
    items: List[RecordingResponse]
