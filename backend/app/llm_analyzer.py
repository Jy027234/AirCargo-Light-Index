"""
Mock LLM Analyzer
-----------------
生产环境替换点：
- OpenAI / 私有化模型 / 本地模型服务
- 输入：raw_text + source_type
- 输出：统一 normalized facts

当前用规则模拟大模型抽取，确保 Demo 可离线运行。
"""
import re
from typing import Any


def analyze_text(raw_text: str, source_type: str = "mixed") -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []

    # Flight header: FFM/8 1/Y87451/27SEP/NKG/B2437
    flight_no = None
    flight_date = None
    origin = None
    header = re.search(r"1/([A-Z0-9]+)/([0-9]{2}[A-Z]{3})/([A-Z]{3})", raw_text)
    if header:
        flight_no, flight_date, origin = header.group(1), header.group(2), header.group(3)

    current_uld = None
    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        m_uld = re.match(r"ULD/([A-Z0-9]+)", line)
        if m_uld:
            current_uld = m_uld.group(1)
            facts.append({
                "fact_type": "uld_declared",
                "flight_no": flight_no,
                "flight_date": flight_date,
                "origin": origin,
                "uld_id": current_uld,
                "metadata_json": "{}",
            })
            continue

        # AWB: 871-54322682NKGDEN/T7K202.0MC0.92/CHEMICAL
        m_awb = re.match(
            r"(?P<awb>\d{3}-\d+)(?P<origin>[A-Z]{3})(?P<dest>[A-Z]{3})/[^K]*K(?P<kg>[0-9.]+)MC(?P<mc>[0-9.]+)(?:T(?P<pieces>\d+))?/(?P<cargo>.+)",
            line,
        )
        if m_awb:
            origin2 = m_awb.group("origin")
            dest = m_awb.group("dest")
            facts.append({
                "fact_type": "awb",
                "flight_no": flight_no,
                "flight_date": flight_date,
                "origin": origin2,
                "dest": dest,
                "route": f"{origin2}-{dest}",
                "awb_no": m_awb.group("awb"),
                "uld_id": current_uld,
                "cargo_type": m_awb.group("cargo").upper(),
                "pieces": int(m_awb.group("pieces") or 0),
                "weight_kg": float(m_awb.group("kg")),
                "chargeable_weight": float(m_awb.group("mc")),
                "metadata_json": "{}",
            })

    # ULD loading statement line: 1 PAG20766Y8 ORD LD 2,730.0 ELI
    for line in raw_text.splitlines():
        m = re.match(r"\d+\s+([A-Z0-9]+)\s+([A-Z]{3})\s+(LD|Q6|Q7|W2)\s+([0-9,.]+)(?:\s+(.*))?", line.strip())
        if m:
            dest = m.group(2)
            facts.append({
                "fact_type": "uld_loading",
                "flight_no": flight_no or "Y87451",
                "flight_date": flight_date or "27SEP",
                "origin": origin or "NKG",
                "dest": dest,
                "route": f"{origin or 'NKG'}-{dest}",
                "uld_id": m.group(1),
                "position": m.group(3),
                "weight_kg": float(m.group(4).replace(",", "")),
                "cargo_type": (m.group(5) or "").upper(),
                "metadata_json": "{}",
            })

    # Rate policy: NKG-AMS 35.2 26.2 22.2 or NKG-AMS 30.2 22.2 19.2
    for m in re.finditer(r"(NKG-AMS|PVG-AMS)\s+([0-9]+\.?[0-9]*)\s+([0-9]+\.?[0-9]*)\s+([0-9]+\.?[0-9]*)", raw_text):
        facts.append({
            "fact_type": "rate_policy",
            "route": m.group(1),
            "origin": m.group(1).split("-")[0],
            "dest": m.group(1).split("-")[1],
            "price_100kg": float(m.group(2)),
            "price_4t": float(m.group(3)),
            "price_5t": float(m.group(4)),
            "metadata_json": "{}",
        })

    return facts
