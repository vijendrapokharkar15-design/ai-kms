"""HTTP endpoints for control records. Thin layer: all rules live in service.py."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.governance import service
from app.governance.schemas import (
    AuditOut,
    RecordCreate,
    RecordOut,
    RecordUpdate,
    RelationCreate,
    RelationOut,
    RollbackRequest,
    SupersedeOut,
    SupersedeRequest,
    TransitionRequest,
    VersionOut,
)

router = APIRouter(prefix="/records", tags=["records"])

_ERROR_CODES = {
    service.NotFound: status.HTTP_404_NOT_FOUND,
    service.InvalidContent: 422,
    service.InvalidTransition: status.HTTP_409_CONFLICT,
    service.VersionConflict: status.HTTP_409_CONFLICT,
    service.FrozenRecord: status.HTTP_409_CONFLICT,
    service.ApprovalRequired: status.HTTP_403_FORBIDDEN,
}


def _run(fn, *args):
    try:
        return fn(*args)
    except service.GovernanceError as exc:
        code = _ERROR_CODES.get(type(exc), status.HTTP_400_BAD_REQUEST)
        detail = exc.args[0] if exc.args else type(exc).__name__
        raise HTTPException(status_code=code, detail={"error": type(exc).__name__, "message": detail}) from exc


@router.post("", response_model=RecordOut, status_code=status.HTTP_201_CREATED)
def create_record(data: RecordCreate, session: Session = Depends(get_session)):
    return _run(service.create_record, session, data)


@router.get("/{record_id}", response_model=RecordOut)
def get_record(record_id: uuid.UUID, session: Session = Depends(get_session)):
    return _run(service.get_record, session, record_id)


@router.patch("/{record_id}", response_model=RecordOut)
def update_record(record_id: uuid.UUID, data: RecordUpdate, session: Session = Depends(get_session)):
    return _run(service.update_record, session, record_id, data)


@router.post("/{record_id}/transition", response_model=RecordOut)
def transition_record(record_id: uuid.UUID, data: TransitionRequest, session: Session = Depends(get_session)):
    return _run(service.transition_record, session, record_id, data)


@router.post("/{record_id}/supersede", response_model=SupersedeOut)
def supersede_record(record_id: uuid.UUID, data: SupersedeRequest, session: Session = Depends(get_session)):
    old, new = _run(service.supersede_record, session, record_id, data.replacement, data.reason)
    return {"old": old, "new": new}


@router.post("/{record_id}/rollback", response_model=RecordOut)
def rollback_record(record_id: uuid.UUID, data: RollbackRequest, session: Session = Depends(get_session)):
    return _run(service.rollback_record, session, record_id, data)


@router.get("/{record_id}/history", response_model=list[VersionOut])
def record_history(record_id: uuid.UUID, session: Session = Depends(get_session)):
    return _run(service.list_versions, session, record_id)


@router.get("/{record_id}/audit", response_model=list[AuditOut])
def record_audit(record_id: uuid.UUID, session: Session = Depends(get_session)):
    return _run(service.list_audit, session, record_id)


@router.post("/{record_id}/relations", response_model=RelationOut, status_code=status.HTTP_201_CREATED)
def relate_records(record_id: uuid.UUID, data: RelationCreate, session: Session = Depends(get_session)):
    return _run(service.relate_records, session, record_id, data)


@router.get("/{record_id}/relations", response_model=list[RelationOut])
def record_relations(record_id: uuid.UUID, session: Session = Depends(get_session)):
    return _run(service.list_relations, session, record_id)
