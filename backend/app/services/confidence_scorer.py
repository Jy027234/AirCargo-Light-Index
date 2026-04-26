"""Module 5: Confidence Scorer — score each field's extraction confidence."""
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import FieldDictionary, FieldReviewQueue
from .schema_builder import get_field_dict


def score_field(field_name: str, value: Any, raw_text: str, field_dict: dict[str, Any] | None = None) -> float:
    """Calculate confidence score for a single field extraction.

    Returns score between 0.0 and 1.0.
    """
    if value is None:
        return 0.0

    score = 0.5  # Base score

    # 1. Value presence bonus
    score += 0.1

    # 2. Type correctness
    fdef = field_dict.get(field_name, {}) if field_dict else {}
    dtype = fdef.get("data_type", "string")

    if dtype == "integer" and isinstance(value, int):
        score += 0.1
    elif dtype == "float" and isinstance(value, (int, float)):
        score += 0.1
    elif dtype == "string" and isinstance(value, str):
        score += 0.1

    # 3. Format pattern match
    pattern = fdef.get("format_pattern")
    if pattern and isinstance(value, str):
        if re.match(pattern, value):
            score += 0.15
        else:
            score -= 0.2  # Penalty for wrong format

    # 4. Range check
    min_v = fdef.get("min_value")
    max_v = fdef.get("max_value")
    if isinstance(value, (int, float)):
        if min_v is not None and value >= min_v:
            score += 0.05
        if max_v is not None and value <= max_v:
            score += 0.05

    # 5. Text evidence — does the raw text contain the value?
    if isinstance(value, str) and value in raw_text:
        score += 0.1
    elif isinstance(value, (int, float)) and str(value) in raw_text:
        score += 0.1

    # 6. Enum match
    allowed = fdef.get("allowed_values")
    if allowed and isinstance(value, str):
        if value.upper() in [str(a).upper() for a in allowed]:
            score += 0.1

    # 7. Specific field heuristics
    if field_name == "route" and isinstance(value, str):
        if re.match(r"^[A-Z]{3}-[A-Z]{3}$", value):
            score += 0.1

    if field_name in ["origin", "dest"] and isinstance(value, str):
        if re.match(r"^[A-Z]{3}$", value):
            score += 0.1

    if field_name == "flight_date" and isinstance(value, str):
        if re.match(r"^\d{2}[A-Z]{3}$", value):
            score += 0.1

    # Clamp to [0, 1]
    return round(max(0.0, min(1.0, score)), 3)


def score_record(record: dict[str, Any], raw_text: str, db: Session) -> dict[str, Any]:
    """Score all fields in a record.

    Returns {"overall": float, "fields": {field_name: score}}.
    """
    field_dict = get_field_dict(db)
    field_scores = {}

    for fname, fvalue in record.items():
        if fname.startswith("_"):
            continue
        field_scores[fname] = score_field(fname, fvalue, raw_text, field_dict)

    # Overall confidence = average of non-null fields
    non_null_scores = [s for s in field_scores.values() if s > 0]
    overall = round(sum(non_null_scores) / len(non_null_scores), 3) if non_null_scores else 0.0

    return {
        "overall": overall,
        "fields": field_scores,
    }


def determine_review_needed(
    record_scores: dict[str, float],
    overall_threshold: float = 0.7,
    field_threshold: float = 0.5,
) -> tuple[bool, list[str], str]:
    """Determine if a record needs human review.

    Returns (needs_review, low_confidence_fields, reason).
    """
    overall = record_scores.get("overall", 0)
    fields = record_scores.get("fields", {})

    low_fields = [fname for fname, score in fields.items() if score < field_threshold and score > 0]

    if overall < overall_threshold:
        return True, low_fields, f"整体置信度 {overall} 低于阈值 {overall_threshold}"

    if low_fields:
        return True, low_fields, f"字段 {', '.join(low_fields)} 置信度低于阈值 {field_threshold}"

    return False, [], ""


def create_review_items(
    parse_job_id: int,
    parse_result_id: int,
    record: dict[str, Any],
    scores: dict[str, Any],
    low_fields: list[str],
    db: Session,
) -> list[FieldReviewQueue]:
    """Create review queue items for low-confidence fields."""
    items = []
    field_scores = scores.get("fields", {})

    for fname in low_fields:
        fvalue = record.get(fname)
        fscore = field_scores.get(fname, 0)

        item = FieldReviewQueue(
            parse_job_id=parse_job_id,
            parse_result_id=parse_result_id,
            field_name=fname,
            field_value=str(fvalue) if fvalue is not None else None,
            original_value=str(fvalue) if fvalue is not None else None,
            confidence=fscore,
            status="pending",
            suggested_value=None,
        )
        db.add(item)
        items.append(item)

    db.commit()
    return items
