from typing import List, Optional
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.contract import Contract
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.schemas.contract import ContractCreate


def get_project_by_id(db: Session, project_id: int) -> Optional[Project]:
    return db.query(Project).filter(Project.id == project_id).first()


def get_project_by_slug(db: Session, slug: str) -> Optional[Project]:
    return db.query(Project).filter(Project.slug == slug).first()


def get_projects(db: Session, owner_id: Optional[int] = None, skip: int = 0, limit: int = 100) -> List[Project]:
    query = db.query(Project)
    if owner_id:
        query = query.filter(Project.owner_id == owner_id)
    return query.order_by(Project.created_at.desc()).offset(skip).limit(limit).all()


def create_project(db: Session, project_in: ProjectCreate, owner_id: int) -> Project:
    db_project = Project(
        name=project_in.name,
        slug=project_in.slug,
        description=project_in.description,
        owner_id=owner_id,
    )
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


def update_project(db: Session, project: Project, project_in: ProjectUpdate) -> Project:
    if project_in.name is not None:
        project.name = project_in.name
    if project_in.description is not None:
        project.description = project_in.description
    project.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    db.delete(project)
    db.commit()


def get_contracts_by_project(db: Session, project_id: int) -> List[Contract]:
    return db.query(Contract).filter(Contract.project_id == project_id).order_by(Contract.created_at.desc()).all()


def get_contract_by_id(db: Session, contract_id: int) -> Optional[Contract]:
    return db.query(Contract).filter(Contract.id == contract_id).first()


def get_active_contract(db: Session, project_id: int) -> Optional[Contract]:
    return db.query(Contract).filter(
        Contract.project_id == project_id,
        Contract.is_active == True,
    ).first()


def create_contract(db: Session, project_id: int, contract_in: ContractCreate) -> Contract:
    db_contract = Contract(
        project_id=project_id,
        version=contract_in.version,
        title=contract_in.title,
        description=contract_in.description,
        spec_content=contract_in.spec_content,
        spec_format=contract_in.spec_format,
    )
    db.add(db_contract)
    db.commit()
    db.refresh(db_contract)
    return db_contract


def set_active_contract(db: Session, project_id: int, contract_id: int) -> Optional[Contract]:
    db.query(Contract).filter(
        Contract.project_id == project_id,
        Contract.is_active == True,
    ).update({"is_active": False})

    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if contract:
        contract.is_active = True
        db.commit()
        db.refresh(contract)
    return contract


def delete_contract(db: Session, contract: Contract) -> None:
    db.delete(contract)
    db.commit()
