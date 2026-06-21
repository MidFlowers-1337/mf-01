from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Text, Index

from app.core.database import Base


class Recording(Base):
    __tablename__ = "recordings"

    id = Column(Integer, primary_key=True, index=True)
    project_slug = Column(String(100), nullable=False, index=True)
    method = Column(String(10), nullable=False)
    path = Column(String(500), nullable=False)
    query_params = Column(Text, nullable=True)
    headers_summary = Column(Text, nullable=True)
    status_code = Column(Integer, nullable=False)
    response_body_summary = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index("ix_recordings_project_created", "project_slug", "created_at"),
    )
