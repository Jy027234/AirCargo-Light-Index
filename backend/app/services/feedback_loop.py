"""Module 6: Feedback Loop — collect corrected data as training samples."""
import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import FeedbackSample, FieldReviewQueue, ParseResult


def record_correction(
    parse_result_id: int,
    corrected_fields: dict[str, Any],
    db: Session,
    template_code: str = "manual",
    raw_text_snippet: str = "",
    error_type: str | None = None,
) -> FeedbackSample:
    """Record a human correction as a feedback sample.

    Args:
        parse_result_id: The original parse result ID
        corrected_fields: Dict of field_name -> corrected_value
        db: DB session
        template_code: Document template type
        raw_text_snippet: Original text snippet (for context)
        error_type: Classification of the error

    Returns:
        The created FeedbackSample
    """
    # Get original fields
    parse_result = db.query(ParseResult).filter(ParseResult.id == parse_result_id).first()
    original_fields = {}
    if parse_result:
        original_fields = {
            "fact_type": parse_result.fact_type,
            "flight_no": parse_result.flight_no,
            "flight_date": parse_result.flight_date,
            "origin": parse_result.origin,
            "dest": parse_result.dest,
            "route": parse_result.route,
            "awb_no": parse_result.awb_no,
            "uld_id": parse_result.uld_id,
            "position": parse_result.position,
            "cargo_type": parse_result.cargo_type,
            "pieces": parse_result.pieces,
            "weight_kg": parse_result.weight_kg,
            "chargeable_weight": parse_result.chargeable_weight,
            "price_100kg": parse_result.price_100kg,
            "price_4t": parse_result.price_4t,
            "price_5t": parse_result.price_5t,
        }
        # Remove None values
        original_fields = {k: v for k, v in original_fields.items() if v is not None}

        if not raw_text_snippet:
            raw_text_snippet = parse_result.parse_job.raw_input.raw_text[:500] if parse_result.parse_job and parse_result.parse_job.raw_input else ""

    # Determine error type if not provided
    if not error_type:
        error_type = _classify_error(original_fields, corrected_fields)

    sample = FeedbackSample(
        template_code=template_code,
        raw_text_snippet=raw_text_snippet[:1000],
        correct_fields=json.dumps(corrected_fields, ensure_ascii=False),
        original_fields=json.dumps(original_fields, ensure_ascii=False) if original_fields else None,
        error_type=error_type,
        quality_score=1.0,
    )
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


def _classify_error(original: dict[str, Any], corrected: dict[str, Any]) -> str:
    """Classify the type of error based on original vs corrected."""
    # Check for hallucination (field exists in original but not in corrected)
    orig_keys = set(original.keys())
    corr_keys = set(corrected.keys())

    if orig_keys - corr_keys:
        return "hallucination"

    # Check for missing fields
    if corr_keys - orig_keys:
        return "missing_field"

    # Check for format errors
    for key in orig_keys & corr_keys:
        orig_val = original.get(key)
        corr_val = corrected.get(key)
        if orig_val != corr_val:
            if isinstance(orig_val, str) and isinstance(corr_val, str):
                # Check if it's a case/format difference
                if orig_val.upper() == corr_val.upper():
                    return "format_error"
            return "misclassification"

    return "other"


def get_feedback_prompt_samples(template_code: str, db: Session, limit: int = 5) -> list[dict[str, Any]]:
    """Get high-quality feedback samples to include in LLM prompts.

    Returns list of {raw_text_snippet, correct_fields, error_type}.
    """
    samples = (
        db.query(FeedbackSample)
        .filter(FeedbackSample.template_code == template_code)
        .filter(FeedbackSample.quality_score >= 0.8)
        .order_by(FeedbackSample.usage_count.asc())  # Prefer less-used samples
        .limit(limit)
        .all()
    )

    result = []
    for s in samples:
        result.append({
            "raw_text_snippet": s.raw_text_snippet,
            "correct_fields": json.loads(s.correct_fields) if s.correct_fields else {},
            "error_type": s.error_type,
        })
        # Increment usage count
        s.usage_count += 1
        s.last_used_at = __import__("datetime").datetime.utcnow()

    db.commit()
    return result


def build_few_shot_prompt(template_code: str, db: Session) -> str:
    """Build few-shot examples from feedback samples for LLM prompt."""
    samples = get_feedback_prompt_samples(template_code, db, limit=3)
    if not samples:
        return ""

    lines = ["## 参考示例（已验证的正确抽取）", ""]
    for i, s in enumerate(samples, 1):
        lines.append(f"### 示例 {i}")
        lines.append(f"文本片段: {s['raw_text_snippet'][:200]}...")
        lines.append(f"正确结果: {json.dumps(s['correct_fields'], ensure_ascii=False)}")
        if s["error_type"]:
            lines.append(f"注意: 避免 {s['error_type']} 类错误")
        lines.append("")

    return "\n".join(lines)


def get_correction_stats(db: Session, template_code: str | None = None) -> dict[str, Any]:
    """Get statistics about corrections for analytics."""
    query = db.query(FeedbackSample)
    if template_code:
        query = query.filter(FeedbackSample.template_code == template_code)

    total = query.count()
    if total == 0:
        return {"total": 0, "error_types": {}, "avg_quality": 0}

    # Error type distribution
    from sqlalchemy import func
    type_dist = (
        query.with_entities(FeedbackSample.error_type, func.count(FeedbackSample.id))
        .group_by(FeedbackSample.error_type)
        .all()
    )

    # Average quality
    avg_quality = query.with_entities(func.avg(FeedbackSample.quality_score)).scalar() or 0

    return {
        "total": total,
        "error_types": {t: c for t, c in type_dist if t},
        "avg_quality": round(float(avg_quality), 3),
    }
