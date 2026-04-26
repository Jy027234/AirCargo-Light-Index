"""Module 2 & 3: Schema Builder — construct extraction schema per template + field dictionary."""
import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import FieldDictionary, TemplateRule


# Default field definitions
DEFAULT_FIELDS = [
    {"field_name": "fact_type", "display_name": "事实类型", "data_type": "enum", "allowed_values": json.dumps(["awb", "uld_declared", "uld_loading", "rate_policy"])},
    {"field_name": "flight_no", "display_name": "航班号", "data_type": "string", "format_pattern": r"^[A-Z0-9]{3,8}$"},
    {"field_name": "flight_date", "display_name": "航班日期", "data_type": "date", "format_pattern": r"^\d{2}[A-Z]{3}$"},
    {"field_name": "origin", "display_name": "始发地", "data_type": "string", "format_pattern": r"^[A-Z]{3}$", "unit": "IATA"},
    {"field_name": "dest", "display_name": "目的地", "data_type": "string", "format_pattern": r"^[A-Z]{3}$", "unit": "IATA"},
    {"field_name": "route", "display_name": "航线", "data_type": "string", "format_pattern": r"^[A-Z]{3}-[A-Z]{3}$"},
    {"field_name": "awb_no", "display_name": "运单号", "data_type": "string", "format_pattern": r"^\d{3}-\d+$"},
    {"field_name": "uld_id", "display_name": "ULD编号", "data_type": "string", "format_pattern": r"^[A-Z]{3}\d+[A-Z0-9]+$"},
    {"field_name": "position", "display_name": "舱位", "data_type": "enum", "allowed_values": json.dumps(["LD", "Q6", "Q7", "W2"])},
    {"field_name": "cargo_type", "display_name": "货物品类", "data_type": "string"},
    {"field_name": "pieces", "display_name": "件数", "data_type": "integer", "min_value": 0, "max_value": 99999},
    {"field_name": "weight_kg", "display_name": "重量", "data_type": "float", "min_value": 0, "max_value": 999999, "unit": "kg"},
    {"field_name": "chargeable_weight", "display_name": "计费重量", "data_type": "float", "min_value": 0, "max_value": 999999},
    {"field_name": "price_100kg", "display_name": "100kg运价", "data_type": "float", "min_value": 0, "max_value": 99999, "unit": "CNY"},
    {"field_name": "price_4t", "display_name": "4吨运价", "data_type": "float", "min_value": 0, "max_value": 99999, "unit": "CNY"},
    {"field_name": "price_5t", "display_name": "5吨运价", "data_type": "float", "min_value": 0, "max_value": 99999, "unit": "CNY"},
]


def seed_default_fields(db: Session) -> None:
    """Seed default field dictionary if empty."""
    count = db.query(FieldDictionary).count()
    if count > 0:
        return
    for f in DEFAULT_FIELDS:
        db.add(FieldDictionary(**f))
    db.commit()


def get_field_dict(db: Session) -> dict[str, dict[str, Any]]:
    """Return all field definitions as a dict keyed by field_name."""
    seed_default_fields(db)
    fields = db.query(FieldDictionary).all()
    result = {}
    for f in fields:
        result[f.field_name] = {
            "display_name": f.display_name,
            "data_type": f.data_type,
            "unit": f.unit,
            "format_pattern": f.format_pattern,
            "min_value": f.min_value,
            "max_value": f.max_value,
            "allowed_values": json.loads(f.allowed_values) if f.allowed_values else None,
            "is_required": f.is_required,
        }
    return result


def build_extraction_schema(template_code: str, db: Session) -> dict[str, Any]:
    """Build a JSON schema for LLM extraction based on template + field dictionary.

    Returns schema dict with:
        - template_code, template_name
        - required_fields, optional_fields
        - field_definitions (with type, format, constraints)
        - system_prompt (ready to send to LLM)
    """
    seed_default_fields(db)

    tmpl = db.query(TemplateRule).filter(TemplateRule.template_code == template_code).first()
    if not tmpl:
        tmpl = db.query(TemplateRule).filter(TemplateRule.template_code == "manual").first()

    required = json.loads(tmpl.required_fields or "[]") if tmpl else []
    optional = json.loads(tmpl.optional_fields or "[]") if tmpl else []

    field_dict = get_field_dict(db)

    field_defs = {}
    for fname in required + optional:
        fdef = field_dict.get(fname, {})
        field_defs[fname] = {
            "type": fdef.get("data_type", "string"),
            "description": fdef.get("display_name", fname),
            "required": fname in required,
        }
        if fdef.get("format_pattern"):
            field_defs[fname]["pattern"] = fdef["format_pattern"]
        if fdef.get("allowed_values"):
            field_defs[fname]["enum"] = fdef["allowed_values"]
        if fdef.get("unit"):
            field_defs[fname]["unit"] = fdef["unit"]

    # Build system prompt
    system_prompt = _build_system_prompt(template_code, tmpl.template_name if tmpl else "通用", required, optional, field_defs)

    return {
        "template_code": template_code,
        "template_name": tmpl.template_name if tmpl else "通用模板",
        "required_fields": required,
        "optional_fields": optional,
        "field_definitions": field_defs,
        "system_prompt": system_prompt,
    }


def _build_system_prompt(template_code: str, template_name: str, required: list[str], optional: list[str], field_defs: dict) -> str:
    """Build a strict system prompt that turns LLM into a 'controlled form filler'."""

    lines = [
        f"你是一个航空货运数据提取专家。当前处理的是【{template_name}】。",
        "",
        "## 任务",
        "从用户提供的文本中，提取结构化货运数据。",
        "",
        "## 输出格式",
        "必须返回一个JSON对象，包含 `records` 数组。每个 record 是一个对象，字段如下：",
        "",
    ]

    for fname in required + optional:
        fd = field_defs.get(fname, {})
        req_mark = "【必填】" if fname in required else "【可选】"
        type_info = fd.get("type", "string")
        if fd.get("unit"):
            type_info += f"，单位：{fd['unit']}"
        if fd.get("pattern"):
            type_info += f"，格式：{fd['pattern']}"
        if fd.get("enum"):
            type_info += f"，可选值：{', '.join(map(str, fd['enum']))}"
        lines.append(f"- `{fname}` {req_mark} — {fd.get('description', fname)} ({type_info})")

    lines.extend([
        "",
        "## 严格规则",
        "1. 只能使用上述列出的字段，不要添加任何额外字段。",
        "2. 未知或缺失的字段必须填 `null`，不能编造数据。",
        "3. 数值字段必须是数字类型，不要用字符串。",
        "4. 日期格式必须是 ddMMM (如 27SEP)。",
        "5. 航线格式必须是 XXX-XXX (如 NKG-ORD)。",
        "6. 重量单位必须是公斤(kg)。",
        "7. 如果文本中有多条记录，返回多个 record。",
        "8. 每条 record 必须包含 `fact_type` 字段，值为以下之一：awb, uld_declared, uld_loading, rate_policy。",
        "",
        "## 输出示例",
        '{"records": [{"fact_type": "awb", "flight_no": "Y87451", "flight_date": "27SEP", "origin": "NKG", "dest": "ORD", "route": "NKG-ORD", "awb_no": "871-54322682", "uld_id": "PAG20451Y8", "cargo_type": "CHEMICAL", "pieces": 200, "weight_kg": 202.0, "chargeable_weight": 0.92, "price_100kg": null, "price_4t": null, "price_5t": null}]}',
    ])

    return "\n".join(lines)


def build_user_prompt(raw_text: str, schema: dict[str, Any]) -> str:
    """Build user prompt with the raw text and schema context."""
    return f"""请从以下文本中提取结构化数据，严格按照系统提示的字段和格式要求。

【文本内容】
{raw_text}

请返回JSON格式数据。"""
