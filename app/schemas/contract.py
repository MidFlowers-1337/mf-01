from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ContractBase(BaseModel):
    version: str
    title: Optional[str] = None
    description: Optional[str] = None
    spec_format: str = "json"


class ContractCreate(ContractBase):
    spec_content: str


class ContractUploadRequest(BaseModel):
    version: str
    title: Optional[str] = None
    description: Optional[str] = None
    spec_content: str
    spec_format: str = "json"


class ContractUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ContractResponse(ContractBase):
    id: int
    project_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ContractDetailResponse(ContractResponse):
    spec_content: str


class MockRouteInfo(BaseModel):
    method: str
    path: str
    summary: Optional[str] = None
