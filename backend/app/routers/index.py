"""Index router — overview, routes, history, recalculate."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..database import get_db
from ..models import IndexResult
from ..schemas import IndexItem, ApiResponse
from ..services.formula_engine import recalc_indexes

router = APIRouter(prefix="/api/index", tags=["index"])


@router.get("/overview")
def index_overview(db: Session = Depends(get_db)):
    rows = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "global")
        .order_by(IndexResult.id)
        .all()
    )
    return {
        "success": True,
        "data": [
            IndexItem(
                code=r.code,
                name=r.name,
                scope=r.scope,
                route=r.route,
                value=r.value,
                unit=r.unit,
                explanation=r.explanation,
            )
            for r in rows
        ],
    }


@router.get("/routes")
def route_indexes(db: Session = Depends(get_db)):
    rows = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "route")
        .order_by(IndexResult.value.desc())
        .all()
    )
    return {
        "success": True,
        "data": [
            IndexItem(
                code=r.code,
                name=r.name,
                scope=r.scope,
                route=r.route,
                value=r.value,
                unit=r.unit,
                explanation=r.explanation,
            )
            for r in rows
        ],
    }


@router.get("/history")
def index_history(code: str | None = None, days: int = 30, db: Session = Depends(get_db)):
    """Return historical index values. For now returns current snapshot
    (full history tracking can be added later with a dedicated history table)."""
    query = db.query(IndexResult)
    if code:
        query = query.filter(IndexResult.code == code)
    rows = query.order_by(IndexResult.created_at.desc()).limit(days * 10).all()
    return {
        "success": True,
        "data": [
            {
                "code": r.code,
                "name": r.name,
                "value": r.value,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/recalculate", response_model=ApiResponse)
def recalculate(db: Session = Depends(get_db)):
    results = recalc_indexes(db)
    return ApiResponse(message=f"Recalculated {len(results)} indexes")
