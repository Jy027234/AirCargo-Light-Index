"""Records router — list, delete normalized facts."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import NormalizedFact
from ..schemas import RecordsListResponse, NormalizedFactItem, BatchDeleteRequest, ApiResponse
from ..services.formula_engine import recalc_indexes

router = APIRouter(prefix="/api/records", tags=["records"])


@router.get("", response_model=RecordsListResponse)
def list_records(
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    fact_type: str | None = None,
    route: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(NormalizedFact)
    if fact_type:
        query = query.filter(NormalizedFact.fact_type == fact_type)
    if route:
        query = query.filter(NormalizedFact.route == route)
    total = query.count()
    rows = query.order_by(NormalizedFact.id.desc()).offset(offset).limit(limit).all()
    return RecordsListResponse(
        data=[NormalizedFactItem.model_validate(r) for r in rows],
        total=total,
    )


@router.delete("/{record_id}", response_model=ApiResponse)
def delete_record(record_id: int, db: Session = Depends(get_db)):
    fact = db.query(NormalizedFact).filter(NormalizedFact.id == record_id).first()
    if not fact:
        return ApiResponse(success=False, message="Record not found")
    db.delete(fact)
    db.commit()
    recalc_indexes(db)
    return ApiResponse(message="Record deleted and indexes recalculated")


@router.post("/batch-delete", response_model=ApiResponse)
def batch_delete(req: BatchDeleteRequest, db: Session = Depends(get_db)):
    deleted = (
        db.query(NormalizedFact)
        .filter(NormalizedFact.id.in_(req.ids))
        .delete(synchronize_session=False)
    )
    db.commit()
    recalc_indexes(db)
    return ApiResponse(message=f"Deleted {deleted} records and recalculated indexes")
