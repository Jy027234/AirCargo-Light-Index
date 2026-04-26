"""Governance router — parse jobs, review queue, feedback samples."""
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..database import get_db
from ..models import ParseJob, ParseResult, FieldReviewQueue, FeedbackSample, NormalizedFact
from ..schemas import (
    ParseJobListResponse,
    ParseResultListResponse,
    ReviewQueueListResponse,
    ReviewActionRequest,
    ReviewBatchActionRequest,
    FeedbackSampleListResponse,
    GovernanceStatsResponse,
    ApiResponse,
)
from ..services.feedback_loop import record_correction
from ..services.formula_engine import recalc_indexes

router = APIRouter(prefix="/api/governance", tags=["governance"])


# ---------------------------------------------------------------------------
# Parse Jobs
# ---------------------------------------------------------------------------
@router.get("/jobs", response_model=ParseJobListResponse)
def list_jobs(
    status: str | None = Query(None),
    needs_review: bool | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List parse jobs with optional filtering."""
    query = db.query(ParseJob)
    if status:
        query = query.filter(ParseJob.status == status)
    if needs_review is not None:
        query = query.filter(ParseJob.needs_review == needs_review)

    total = query.count()
    jobs = query.order_by(ParseJob.created_at.desc()).offset(skip).limit(limit).all()
    return ParseJobListResponse(data=jobs, total=total)


@router.get("/jobs/{job_id}", response_model=ParseJobListResponse)
def get_job(job_id: int, db: Session = Depends(get_db)):
    """Get a single parse job with its results."""
    job = db.query(ParseJob).filter(ParseJob.id == job_id).first()
    if not job:
        return ParseJobListResponse(success=False, message="Job not found", data=[], total=0)
    return ParseJobListResponse(data=[job], total=1)


@router.get("/jobs/{job_id}/results", response_model=ParseResultListResponse)
def get_job_results(
    job_id: int,
    status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Get all parse results for a job."""
    query = db.query(ParseResult).filter(ParseResult.parse_job_id == job_id)
    if status:
        query = query.filter(ParseResult.status == status)
    results = query.all()
    return ParseResultListResponse(data=results, total=len(results))


# ---------------------------------------------------------------------------
# Review Queue
# ---------------------------------------------------------------------------
@router.get("/reviews", response_model=ReviewQueueListResponse)
def list_reviews(
    status: str | None = Query("pending"),
    parse_job_id: int | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List review queue items."""
    query = db.query(FieldReviewQueue)
    if status:
        query = query.filter(FieldReviewQueue.status == status)
    if parse_job_id:
        query = query.filter(FieldReviewQueue.parse_job_id == parse_job_id)

    total = query.count()
    items = query.order_by(FieldReviewQueue.confidence.asc()).offset(skip).limit(limit).all()
    return ReviewQueueListResponse(data=items, total=total)


@router.post("/reviews/{item_id}/action", response_model=ApiResponse)
def review_action(
    item_id: int,
    req: ReviewActionRequest,
    db: Session = Depends(get_db),
):
    """Confirm, correct, or reject a review queue item."""
    item = db.query(FieldReviewQueue).filter(FieldReviewQueue.id == item_id).first()
    if not item:
        return ApiResponse(success=False, message="Review item not found")

    from datetime import datetime

    if req.action == "confirm":
        item.status = "confirmed"
        item.reviewed_by = req.reviewed_by
        item.reviewed_at = datetime.utcnow()
    elif req.action == "correct":
        item.status = "corrected"
        item.corrected_value = req.corrected_value
        item.review_notes = req.review_notes
        item.reviewed_by = req.reviewed_by
        item.reviewed_at = datetime.utcnow()

        # Update the corresponding ParseResult field
        pr = db.query(ParseResult).filter(ParseResult.id == item.parse_result_id).first()
        if pr and item.field_name:
            setattr(pr, item.field_name, req.corrected_value)
            pr.status = "corrected"
    elif req.action == "reject":
        item.status = "rejected"
        item.review_notes = req.review_notes
        item.reviewed_by = req.reviewed_by
        item.reviewed_at = datetime.utcnow()
    else:
        return ApiResponse(success=False, message=f"Unknown action: {req.action}")

    db.commit()

    # Check if all review items for this job are resolved
    _check_job_review_complete(item.parse_job_id, db)

    return ApiResponse(message=f"Review item {req.action}ed")


@router.post("/reviews/batch-action", response_model=ApiResponse)
def review_batch_action(
    req: ReviewBatchActionRequest,
    db: Session = Depends(get_db),
):
    """Batch confirm/reject review items."""
    items = db.query(FieldReviewQueue).filter(FieldReviewQueue.id.in_(req.item_ids)).all()
    from datetime import datetime

    job_ids = set()
    for item in items:
        if req.action == "confirm":
            item.status = "confirmed"
        elif req.action == "reject":
            item.status = "rejected"
        else:
            continue
        item.reviewed_by = req.reviewed_by
        item.reviewed_at = datetime.utcnow()
        job_ids.add(item.parse_job_id)

    db.commit()

    for jid in job_ids:
        _check_job_review_complete(jid, db)

    return ApiResponse(message=f"Batch {req.action} applied to {len(items)} items")


def _check_job_review_complete(job_id: int, db: Session) -> None:
    """Check if all review items for a job are resolved, update job status."""
    pending = (
        db.query(FieldReviewQueue)
        .filter(FieldReviewQueue.parse_job_id == job_id)
        .filter(FieldReviewQueue.status == "pending")
        .count()
    )

    if pending == 0:
        job = db.query(ParseJob).filter(ParseJob.id == job_id).first()
        if job:
            job.status = "approved"
            job.needs_review = False
            job.reviewed_at = __import__("datetime").datetime.utcnow()
            db.commit()

            # Import approved/corrected results
            _import_job_results(job_id, db)


def _import_job_results(job_id: int, db: Session) -> int:
    """Import approved or corrected parse results into NormalizedFact."""
    results = (
        db.query(ParseResult)
        .filter(ParseResult.parse_job_id == job_id)
        .filter(ParseResult.status.in_(["approved", "corrected"]))
        .filter(ParseResult.is_imported == False)
        .all()
    )
    count = 0
    for pr in results:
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
    recalc_indexes(db)
    return count


# ---------------------------------------------------------------------------
# Parse Result Operations
# ---------------------------------------------------------------------------
@router.post("/results/{result_id}/approve", response_model=ApiResponse)
def approve_result(result_id: int, db: Session = Depends(get_db)):
    """Manually approve a parse result and import it."""
    pr = db.query(ParseResult).filter(ParseResult.id == result_id).first()
    if not pr:
        return ApiResponse(success=False, message="Parse result not found")

    pr.status = "approved"
    db.commit()

    _import_job_results(pr.parse_job_id, db)
    return ApiResponse(message="Result approved and imported")


@router.post("/results/{result_id}/reject", response_model=ApiResponse)
def reject_result(result_id: int, db: Session = Depends(get_db)):
    """Reject a parse result."""
    pr = db.query(ParseResult).filter(ParseResult.id == result_id).first()
    if not pr:
        return ApiResponse(success=False, message="Parse result not found")

    pr.status = "rejected"
    db.commit()
    return ApiResponse(message="Result rejected")


@router.post("/results/{result_id}/correct", response_model=ApiResponse)
def correct_result(
    result_id: int,
    corrected_fields: dict[str, Any],
    db: Session = Depends(get_db),
):
    """Apply corrections to a parse result and record feedback."""
    pr = db.query(ParseResult).filter(ParseResult.id == result_id).first()
    if not pr:
        return ApiResponse(success=False, message="Parse result not found")

    # Apply corrections
    for field, value in corrected_fields.items():
        if hasattr(pr, field):
            setattr(pr, field, value)

    pr.status = "corrected"
    db.commit()

    # Record feedback sample
    template_code = pr.parse_job.detected_template if pr.parse_job else "manual"
    raw_text = ""
    if pr.parse_job and pr.parse_job.raw_input:
        raw_text = pr.parse_job.raw_input.raw_text[:500]

    record_correction(
        parse_result_id=result_id,
        corrected_fields=corrected_fields,
        db=db,
        template_code=template_code or "manual",
        raw_text_snippet=raw_text,
    )

    _import_job_results(pr.parse_job_id, db)
    return ApiResponse(message="Result corrected, feedback recorded, and imported")


# ---------------------------------------------------------------------------
# Feedback Samples
# ---------------------------------------------------------------------------
@router.get("/feedback", response_model=FeedbackSampleListResponse)
def list_feedback(
    template_code: str | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List feedback samples."""
    query = db.query(FeedbackSample)
    if template_code:
        query = query.filter(FeedbackSample.template_code == template_code)

    total = query.count()
    samples = query.order_by(FeedbackSample.created_at.desc()).offset(skip).limit(limit).all()
    return FeedbackSampleListResponse(data=samples, total=total)


@router.delete("/feedback/{sample_id}", response_model=ApiResponse)
def delete_feedback(sample_id: int, db: Session = Depends(get_db)):
    """Delete a feedback sample."""
    sample = db.query(FeedbackSample).filter(FeedbackSample.id == sample_id).first()
    if not sample:
        return ApiResponse(success=False, message="Sample not found")
    db.delete(sample)
    db.commit()
    return ApiResponse(message="Sample deleted")


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------
@router.get("/stats", response_model=GovernanceStatsResponse)
def get_stats(db: Session = Depends(get_db)):
    """Get governance overview statistics."""
    total_jobs = db.query(ParseJob).count()
    pending_review = db.query(ParseJob).filter(ParseJob.needs_review == True).count()
    approved = db.query(ParseJob).filter(ParseJob.status == "approved").count()
    rejected = db.query(ParseJob).filter(ParseJob.status == "rejected").count()

    avg_conf = (
        db.query(func.avg(ParseResult.overall_confidence))
        .filter(ParseResult.overall_confidence.isnot(None))
        .scalar()
    ) or 0.0

    # Error type distribution from feedback samples
    error_types = {}
    rows = (
        db.query(FeedbackSample.error_type, func.count(FeedbackSample.id))
        .group_by(FeedbackSample.error_type)
        .all()
    )
    for et, cnt in rows:
        if et:
            error_types[et] = cnt

    return GovernanceStatsResponse(
        total_jobs=total_jobs,
        pending_review=pending_review,
        approved=approved,
        rejected=rejected,
        avg_confidence=round(float(avg_conf), 3),
        error_types=error_types,
    )
