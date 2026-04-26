"""Export router — JSON and Excel export."""
import io
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from openpyxl import Workbook

from ..database import get_db
from ..models import IndexResult
from ..schemas import ExportData, IndexItem

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/json")
def export_json(db: Session = Depends(get_db)):
    overview = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "global")
        .order_by(IndexResult.id)
        .all()
    )
    routes = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "route")
        .order_by(IndexResult.value.desc())
        .all()
    )
    return ExportData(
        product="AirCargo Light Index",
        version="1.0.0",
        overview=[
            IndexItem(
                code=r.code, name=r.name, scope=r.scope, route=r.route,
                value=r.value, unit=r.unit, explanation=r.explanation,
            )
            for r in overview
        ],
        routes=[
            IndexItem(
                code=r.code, name=r.name, scope=r.scope, route=r.route,
                value=r.value, unit=r.unit, explanation=r.explanation,
            )
            for r in routes
        ],
    )


@router.get("/excel")
def export_excel(db: Session = Depends(get_db)):
    overview = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "global")
        .order_by(IndexResult.id)
        .all()
    )
    routes = (
        db.query(IndexResult)
        .filter(IndexResult.scope == "route")
        .order_by(IndexResult.value.desc())
        .all()
    )

    wb = Workbook()
    # Global sheet
    ws1 = wb.active
    ws1.title = "全局指数"
    ws1.append(["代码", "名称", "值", "单位", "说明"])
    for r in overview:
        ws1.append([r.code, r.name, r.value, r.unit, r.explanation])

    # Routes sheet
    ws2 = wb.create_sheet(title="航线指数")
    ws2.append(["航线", "指标", "值", "单位", "说明"])
    for r in routes:
        ws2.append([r.route, r.name, r.value, r.unit, r.explanation])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=aircargo_index.xlsx"},
    )
