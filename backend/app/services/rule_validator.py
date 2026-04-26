"""Module 4: Rule Validator — validate extracted data against business rules."""
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import FieldDictionary
from .schema_builder import get_field_dict


class ValidationError:
    def __init__(self, field: str, value: Any, rule: str, message: str, severity: str = "error"):
        self.field = field
        self.value = value
        self.rule = rule
        self.message = message
        self.severity = severity  # error, warning

    def to_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "value": self.value,
            "rule": self.rule,
            "message": self.message,
            "severity": self.severity,
        }


def validate_record(record: dict[str, Any], template_code: str, db: Session) -> list[dict[str, Any]]:
    """Validate a single extracted record against all rules.

    Returns list of error dicts. Empty list means all passed.
    """
    errors: list[ValidationError] = []
    field_dict = get_field_dict(db)

    # 1. Field-level validation (type, format, range)
    for fname, fvalue in record.items():
        if fvalue is None:
            continue
        fdef = field_dict.get(fname)
        if not fdef:
            continue

        # Type check
        if fdef["data_type"] == "integer" and not isinstance(fvalue, int):
            try:
                int(fvalue)
            except (ValueError, TypeError):
                errors.append(ValidationError(fname, fvalue, "type_check", f"{fname} 应为整数"))

        if fdef["data_type"] == "float" and not isinstance(fvalue, (int, float)):
            try:
                float(fvalue)
            except (ValueError, TypeError):
                errors.append(ValidationError(fname, fvalue, "type_check", f"{fname} 应为数值"))

        # Format pattern check
        if fdef.get("format_pattern") and isinstance(fvalue, str):
            if not re.match(fdef["format_pattern"], str(fvalue)):
                errors.append(ValidationError(
                    fname, fvalue, "format_check",
                    f"{fname} 格式不符，期望匹配: {fdef['format_pattern']}"
                ))

        # Range check
        if fdef.get("min_value") is not None and isinstance(fvalue, (int, float)):
            if fvalue < fdef["min_value"]:
                errors.append(ValidationError(
                    fname, fvalue, "range_check",
                    f"{fname} 值 {fvalue} 小于最小值 {fdef['min_value']}",
                    "warning"
                ))

        if fdef.get("max_value") is not None and isinstance(fvalue, (int, float)):
            if fvalue > fdef["max_value"]:
                errors.append(ValidationError(
                    fname, fvalue, "range_check",
                    f"{fname} 值 {fvalue} 超过最大值 {fdef['max_value']}",
                    "warning"
                ))

        # Enum check
        if fdef.get("allowed_values") and fvalue is not None:
            allowed = fdef["allowed_values"]
            if isinstance(allowed, list) and str(fvalue).upper() not in [str(a).upper() for a in allowed]:
                errors.append(ValidationError(
                    fname, fvalue, "enum_check",
                    f"{fname} 值 '{fvalue}' 不在允许列表中: {allowed}",
                    "warning"
                ))

    # 2. Cross-field validation
    errors.extend(_cross_field_validation(record, template_code))

    # 3. Business rule validation
    errors.extend(_business_rule_validation(record, template_code))

    return [e.to_dict() for e in errors]


def _cross_field_validation(record: dict[str, Any], template_code: str) -> list[ValidationError]:
    """Validate consistency across fields."""
    errors: list[ValidationError] = []

    origin = record.get("origin")
    dest = record.get("dest")
    route = record.get("route")

    # Route must match origin-dest
    if route and origin and dest:
        expected = f"{origin}-{dest}"
        if route != expected:
            errors.append(ValidationError(
                "route", route, "route_consistency",
                f"航线 {route} 与始发地-目的地 {expected} 不一致",
                "error"
            ))

    # If origin and dest present but route missing, suggest it
    if origin and dest and not route:
        errors.append(ValidationError(
            "route", None, "route_missing",
            f"建议补充航线: {origin}-{dest}",
            "warning"
        ))

    # AWB number format: 3-digit prefix + 8-digit number
    awb = record.get("awb_no")
    if awb and isinstance(awb, str):
        if not re.match(r"^\d{3}-?\d{8}$", awb.replace("-", "")):
            errors.append(ValidationError(
                "awb_no", awb, "awb_format",
                "运单号格式可能不正确，应为 3位前缀+8位数字",
                "warning"
            ))

    # ULD ID format
    uld = record.get("uld_id")
    if uld and isinstance(uld, str):
        if not re.match(r"^[A-Z]{3}\d+[A-Z0-9]{0,4}$", uld):
            errors.append(ValidationError(
                "uld_id", uld, "uld_format",
                "ULD编号格式可能不正确，应为 3位字母+数字",
                "warning"
            ))

    return errors


def _business_rule_validation(record: dict[str, Any], template_code: str) -> list[ValidationError]:
    """Validate business-specific rules."""
    errors: list[ValidationError] = []

    weight = record.get("weight_kg")
    chargeable = record.get("chargeable_weight")

    # Chargeable weight should be >= actual weight (volumetric weight consideration)
    if weight and chargeable:
        if isinstance(weight, (int, float)) and isinstance(chargeable, (int, float)):
            if chargeable < weight * 0.5:  # Unusually low ratio
                errors.append(ValidationError(
                    "chargeable_weight", chargeable, "volume_ratio",
                    f"计费重量({chargeable})与实际重量({weight})比例异常低",
                    "warning"
                ))

    # Price must be positive
    for price_field in ["price_100kg", "price_4t", "price_5t"]:
        price = record.get(price_field)
        if price is not None and isinstance(price, (int, float)) and price <= 0:
            errors.append(ValidationError(
                price_field, price, "price_positive",
                f"{price_field} 必须大于0",
                "error"
            ))

    # Weight must be positive
    if weight is not None and isinstance(weight, (int, float)) and weight <= 0:
        errors.append(ValidationError(
            "weight_kg", weight, "weight_positive",
            "重量必须大于0",
            "error"
        ))

    # Pieces must be positive integer
    pieces = record.get("pieces")
    if pieces is not None and isinstance(pieces, (int, float)) and pieces <= 0:
        errors.append(ValidationError(
            "pieces", pieces, "pieces_positive",
            "件数必须大于0",
            "error"
        ))

    return errors


def validate_batch(records: list[dict[str, Any]], template_code: str, db: Session) -> dict[str, Any]:
    """Validate a batch of records and return summary.

    Returns {"total": N, "passed": N, "failed": N, "errors": [...], "warnings": [...]}
    """
    all_errors = []
    all_warnings = []
    passed = 0

    for i, record in enumerate(records):
        record_errors = validate_record(record, template_code, db)
        record["_record_index"] = i
        record["_validation_errors"] = record_errors

        has_error = any(e["severity"] == "error" for e in record_errors)
        has_warning = any(e["severity"] == "warning" for e in record_errors)

        if has_error:
            for e in record_errors:
                e["record_index"] = i
                if e["severity"] == "error":
                    all_errors.append(e)
                else:
                    all_warnings.append(e)
        else:
            passed += 1
            if has_warning:
                for e in record_errors:
                    e["record_index"] = i
                    all_warnings.append(e)

    return {
        "total": len(records),
        "passed": passed,
        "failed": len(records) - passed,
        "errors": all_errors,
        "warnings": all_warnings,
    }
