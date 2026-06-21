from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.contract import (
    ContractResponse,
    ContractDetailResponse,
    ContractUpdate,
    ContractUploadRequest,
    ContractCreate,
    MockRouteInfo,
)
from app.services.project_service import (
    get_project_by_id,
    get_contracts_by_project,
    get_contract_by_id,
    create_contract,
    set_active_contract,
    get_active_contract,
    delete_contract,
)
from app.services.mock_generator import parse_spec, validate_openapi_spec
from app.services.mock_router import get_mock_router
from app.services.contract_diff import diff_contracts
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/contracts", tags=["contracts"])


def _ensure_project_owner(db, project_id, current_user):
    project = get_project_by_id(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return project


@router.get("", response_model=List[ContractResponse])
def list_contracts(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_project_owner(db, project_id, current_user)
    contracts = get_contracts_by_project(db, project_id)
    return contracts


@router.post("", response_model=ContractDetailResponse, status_code=status.HTTP_201_CREATED)
def upload_contract(
    project_id: int,
    contract_in: ContractUploadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)

    try:
        spec_dict = parse_spec(contract_in.spec_content, contract_in.spec_format)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid spec format: {str(e)}"
        )

    errors = validate_openapi_spec(spec_dict)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid OpenAPI spec: {'; '.join(errors[:3])}"
        )

    contract = create_contract(db, project_id, contract_in)
    return contract


@router.post("/upload-file", response_model=ContractDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_contract_file(
    project_id: int,
    version: str = Form(...),
    title: str = Form(None),
    description: str = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)

    content = await file.read()
    try:
        content_str = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded")

    filename = file.filename or ""
    spec_format = "json"
    if filename.endswith(".yaml") or filename.endswith(".yml"):
        spec_format = "yaml"

    try:
        spec_dict = parse_spec(content_str, spec_format)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid spec format: {str(e)}"
        )

    errors = validate_openapi_spec(spec_dict)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid OpenAPI spec: {'; '.join(errors[:3])}"
        )

    contract_in = ContractCreate(
        version=version,
        title=title,
        description=description,
        spec_content=content_str,
        spec_format=spec_format,
    )
    contract = create_contract(db, project_id, contract_in)
    return contract


@router.get("/{contract_id}", response_model=ContractDetailResponse)
def get_contract(
    project_id: int,
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_project_owner(db, project_id, current_user)
    contract = get_contract_by_id(db, contract_id)
    if not contract or contract.project_id != project_id:
        raise HTTPException(status_code=404, detail="Contract not found")
    return contract


@router.patch("/{contract_id}", response_model=ContractResponse)
def update_contract(
    project_id: int,
    contract_id: int,
    contract_in: ContractUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_project_owner(db, project_id, current_user)
    contract = get_contract_by_id(db, contract_id)
    if not contract or contract.project_id != project_id:
        raise HTTPException(status_code=404, detail="Contract not found")

    if contract_in.title is not None:
        contract.title = contract_in.title
    if contract_in.description is not None:
        contract.description = contract_in.description

    db.commit()
    db.refresh(contract)
    return contract


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract_by_id(
    project_id: int,
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_project_owner(db, project_id, current_user)
    contract = get_contract_by_id(db, contract_id)
    if not contract or contract.project_id != project_id:
        raise HTTPException(status_code=404, detail="Contract not found")

    mock_router = get_mock_router()
    if contract.is_active and mock_router.has_project(contract.project.slug):
        mock_router.unregister_project(contract.project.slug)

    delete_contract(db, contract)
    return None


@router.post("/{contract_id}/activate", response_model=ContractResponse)
def activate_contract(
    project_id: int,
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)
    contract = get_contract_by_id(db, contract_id)
    if not contract or contract.project_id != project_id:
        raise HTTPException(status_code=404, detail="Contract not found")

    updated_contract = set_active_contract(db, project_id, contract_id)

    mock_router = get_mock_router()
    if updated_contract:
        mock_router.register_project(
            project_slug=project.slug,
            spec_content=updated_contract.spec_content,
            spec_format=updated_contract.spec_format,
        )

    return updated_contract


@router.get("/active/routes", response_model=List[MockRouteInfo])
def list_active_mock_routes(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = _ensure_project_owner(db, project_id, current_user)

    mock_router = get_mock_router()
    if not mock_router.has_project(project.slug):
        raise HTTPException(status_code=404, detail="No active contract for this project")

    routes = mock_router.get_mock_routes(project.slug)
    return [MockRouteInfo(**r) for r in routes]


@router.get("/diff")
def diff_contracts_endpoint(
    project_id: int,
    contract_a_id: int,
    contract_b_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_project_owner(db, project_id, current_user)

    contract_a = get_contract_by_id(db, contract_a_id)
    contract_b = get_contract_by_id(db, contract_b_id)

    if not contract_a or contract_a.project_id != project_id:
        raise HTTPException(status_code=404, detail=f"Contract {contract_a_id} not found")
    if not contract_b or contract_b.project_id != project_id:
        raise HTTPException(status_code=404, detail=f"Contract {contract_b_id} not found")

    diff_result = diff_contracts(
        spec_a_content=contract_a.spec_content,
        spec_b_content=contract_b.spec_content,
        spec_format=contract_a.spec_format,
    )
    return diff_result
