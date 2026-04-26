"""Module 1: Template Matcher — identify cargo document type from text/file."""
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import TemplateRule


# Default built-in templates (seeded if DB is empty)
DEFAULT_TEMPLATES = [
    {
        "template_code": "ffm",
        "template_name": "FFM航班货邮报文",
        "description": "Flight Freight Message — 航班货邮舱单报文",
        "match_keywords": json.dumps(["FFM", "ULD/", "AWB", "1/", "B747", "B777", "B787"]),
        "match_regex": json.dumps([r"FFM/\d+", r"1/[A-Z0-9]+/\d{2}[A-Z]{3}/[A-Z]{3}"]),
        "match_file_ext": json.dumps([".txt", ".ffm"]),
        "required_fields": json.dumps(["flight_no", "flight_date", "origin", "awb_no", "weight_kg"]),
        "optional_fields": json.dumps(["dest", "route", "uld_id", "cargo_type", "pieces", "chargeable_weight"]),
        "priority": 10,
    },
    {
        "template_code": "uld_loading",
        "template_name": "ULD装载声明",
        "description": "ULD Certification & Loading Statement",
        "match_keywords": json.dumps(["ULD", "Loading Statement", "Certification", "LD", "Q6", "Q7", "W2"]),
        "match_regex": json.dumps([r"ULD\s+Certification", r"Loading\s+Statement", r"[A-Z0-9]+\s+[A-Z]{3}\s+(LD|Q6|Q7|W2)\s+[\d,.]+"]),
        "match_file_ext": json.dumps([".pdf", ".docx", ".txt"]),
        "required_fields": json.dumps(["uld_id", "dest", "position", "weight_kg"]),
        "optional_fields": json.dumps(["flight_no", "flight_date", "origin", "route", "cargo_type"]),
        "priority": 20,
    },
    {
        "template_code": "rate_policy",
        "template_name": "运价政策",
        "description": "航线公布运价通知",
        "match_keywords": json.dumps(["运价", "公布运价", "航线", "价格发布", "Rate", "Pricing"]),
        "match_regex": json.dumps([r"[A-Z]{3}-[A-Z]{3}\s+\d+\.?\d*\s+\d+\.?\d*\s+\d+\.?\d*", r"运价通知", r"价格发布"]),
        "match_file_ext": json.dumps([".pdf", ".docx", ".xlsx", ".txt"]),
        "required_fields": json.dumps(["route", "price_100kg", "price_4t", "price_5t"]),
        "optional_fields": json.dumps(["origin", "dest"]),
        "priority": 30,
    },
    {
        "template_code": "booking",
        "template_name": "订舱信息表",
        "description": "Booking information sheet",
        "match_keywords": json.dumps(["订舱", "Booking", "舱位", "SO", "Shipping Order"]),
        "match_regex": json.dumps([r"订舱信息", r"Booking\s+No", r"SO\s*#?\s*\d+"]),
        "match_file_ext": json.dumps([".xlsx", ".xls", ".csv", ".pdf"]),
        "required_fields": json.dumps(["route", "weight_kg", "pieces"]),
        "optional_fields": json.dumps(["flight_no", "flight_date", "cargo_type", "awb_no"]),
        "priority": 40,
    },
    {
        "template_code": "manual",
        "template_name": "人工录入表",
        "description": "Manual data entry form",
        "match_keywords": json.dumps([]),
        "match_regex": json.dumps([]),
        "match_file_ext": json.dumps([".xlsx", ".xls", ".csv"]),
        "required_fields": json.dumps(["route", "weight_kg"]),
        "optional_fields": json.dumps(["flight_no", "flight_date", "origin", "dest", "cargo_type", "pieces", "price_100kg"]),
        "priority": 999,
    },
]


def seed_default_templates(db: Session) -> None:
    """Seed default templates if table is empty."""
    count = db.query(TemplateRule).count()
    if count > 0:
        return
    for tmpl in DEFAULT_TEMPLATES:
        db.add(TemplateRule(**tmpl))
    db.commit()


def detect_template(text: str, filename: str | None, db: Session) -> dict[str, Any]:
    """Detect document template from text content and filename.

    Returns {"template_code": str, "confidence": float, "reason": str}
    """
    seed_default_templates(db)

    templates = db.query(TemplateRule).filter(TemplateRule.enabled == True).order_by(TemplateRule.priority).all()

    text_upper = text.upper()
    ext = (filename or "").lower().split(".")[-1] if filename else ""

    scores: list[dict[str, Any]] = []

    for tmpl in templates:
        score = 0.0
        reasons: list[str] = []

        # Keyword matching
        keywords = json.loads(tmpl.match_keywords or "[]")
        if keywords:
            matched = sum(1 for kw in keywords if kw.upper() in text_upper)
            if matched > 0:
                kw_score = min(matched / max(len(keywords) * 0.5, 1), 1.0) * 0.4
                score += kw_score
                reasons.append(f"keywords:{matched}/{len(keywords)}")

        # Regex matching
        regexes = json.loads(tmpl.match_regex or "[]")
        if regexes:
            matched = sum(1 for pat in regexes if re.search(pat, text, re.IGNORECASE))
            if matched > 0:
                rx_score = min(matched / max(len(regexes) * 0.5, 1), 1.0) * 0.35
                score += rx_score
                reasons.append(f"regex:{matched}/{len(regexes)}")

        # File extension matching
        exts = json.loads(tmpl.match_file_ext or "[]")
        if exts and ext:
            if any(ext == e.lstrip(".").lower() for e in exts):
                score += 0.15
                reasons.append(f"ext:{ext}")

        # Heuristic: FFM has very strong signal
        if tmpl.template_code == "ffm" and "FFM/" in text:
            score += 0.3
            reasons.append("strong_ffm_signal")

        # Heuristic: rate policy has price pattern
        if tmpl.template_code == "rate_policy":
            price_lines = re.findall(r"[A-Z]{3}-[A-Z]{3}\s+\d+\.?\d*\s+\d+\.?\d*\s+\d+\.?\d*", text)
            if price_lines:
                score += 0.3
                reasons.append(f"price_lines:{len(price_lines)}")

        if score > 0:
            scores.append({
                "template_code": tmpl.template_code,
                "template_name": tmpl.template_name,
                "confidence": round(min(score, 1.0), 3),
                "reason": "; ".join(reasons),
                "schema": tmpl.schema_definition,
                "required_fields": json.loads(tmpl.required_fields or "[]"),
                "optional_fields": json.loads(tmpl.optional_fields or "[]"),
            })

    if not scores:
        # Fallback to manual / mixed
        manual_tmpl = next((t for t in templates if t.template_code == "manual"), None)
        return {
            "template_code": "manual",
            "template_name": "人工录入表",
            "confidence": 0.5,
            "reason": "no_template_matched",
            "schema": manual_tmpl.schema_definition if manual_tmpl else None,
            "required_fields": json.loads(manual_tmpl.required_fields or "[]") if manual_tmpl else [],
            "optional_fields": json.loads(manual_tmpl.optional_fields or "[]") if manual_tmpl else [],
        }

    # Return highest score
    best = max(scores, key=lambda x: x["confidence"])
    return best
