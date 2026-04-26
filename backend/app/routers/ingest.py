"""Ingest router — text and file upload endpoints with parse governance."""
import io
import os
import uuid
from typing import Any

from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import RawInput, NormalizedFact, ParseResult
from ..schemas import IngestTextRequest, IngestResponse
from ..services.llm_service import analyze_with_governance
from ..services.parser_service import parse_file
from ..services.formula_engine import recalc_indexes

router = APIRouter(prefix="/api/ingest", tags=["ingest"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _import_approved_records(parse_job_id: int, db: Session) -> int:
    """Import approved parse results into NormalizedFact."""
    approved = (
        db.query(ParseResult)
        .filter(ParseResult.parse_job_id == parse_job_id)
        .filter(ParseResult.status.in_(["approved", "corrected"]))
        .filter(ParseResult.is_imported == False)
        .all()
    )
    count = 0
    for pr in approved:
        fact = NormalizedFact(
            raw_input_id=pr.raw_input_id,
            parse_result_id=pr.id,
            fact_type=pr.fact_type,
            flight_no=pr.flight_no,
            flight_date=pr.flight_date,
            origin=pr.origin,
            dest=pr.dest,
            route=pr.route,
            awb_no=pr.awb_no,
            uld_id=pr.uld_id,
            position=pr.position,
            cargo_type=pr.cargo_type,
            pieces=pr.pieces,
            weight_kg=pr.weight_kg,
            chargeable_weight=pr.chargeable_weight,
            price_100kg=pr.price_100kg,
            price_4t=pr.price_4t,
            price_5t=pr.price_5t,
            metadata_json="{}",
        )
        db.add(fact)
        pr.is_imported = True
        count += 1
    db.commit()
    return count


@router.post("/text", response_model=IngestResponse)
def ingest_text(req: IngestTextRequest, db: Session = Depends(get_db)):
    """Ingest raw text, run governance pipeline, store facts, recalc indexes."""
    raw = RawInput(
        source_name=req.source_name,
        source_type=req.source_type,
        raw_text=req.raw_text,
    )
    db.add(raw)
    db.commit()
    db.refresh(raw)

    result = analyze_with_governance(
        raw_text=req.raw_text,
        source_type=req.source_type,
        db=db,
        raw_input_id=raw.id,
        filename=None,
    )

    # Import approved records immediately
    imported = _import_approved_records(result["job_id"], db)

    if result.get("needs_review"):
        recalc_indexes(db)
        return IngestResponse(
            raw_input_id=raw.id,
            facts_created=imported,
            message=f"解析完成，部分记录需要人工复核: {result.get('review_reason', '')}",
        )

    recalc_indexes(db)
    return IngestResponse(
        raw_input_id=raw.id,
        facts_created=imported,
        message="已解析并入库",
    )


@router.post("/file", response_model=IngestResponse)
def ingest_file(
    file: UploadFile = File(...),
    source_type: str = Form("mixed"),
    db: Session = Depends(get_db),
):
    """Upload a file, parse to text, then run governance pipeline."""
    ext = os.path.splitext(file.filename or "")[1]
    unique_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_name)

    content = file.file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Parse file to text
    try:
        text = parse_file(io.BytesIO(content), file.filename or "unknown.txt")
    except Exception as e:
        return IngestResponse(success=False, message=f"Parse error: {e}")

    raw = RawInput(
        source_name=file.filename or "uploaded_file",
        source_type=source_type,
        raw_text=text,
        file_path=file_path,
        file_type=ext.lstrip(".").lower(),
    )
    db.add(raw)
    db.commit()
    db.refresh(raw)

    result = analyze_with_governance(
        raw_text=text,
        source_type=source_type,
        db=db,
        raw_input_id=raw.id,
        filename=file.filename or "unknown.txt",
    )

    imported = _import_approved_records(result["job_id"], db)

    if result.get("needs_review"):
        recalc_indexes(db)
        return IngestResponse(
            raw_input_id=raw.id,
            facts_created=imported,
            message=f"解析完成，部分记录需要人工复核: {result.get('review_reason', '')}",
        )

    recalc_indexes(db)
    return IngestResponse(
        raw_input_id=raw.id,
        facts_created=imported,
        message="文件已解析并入库",
    )
