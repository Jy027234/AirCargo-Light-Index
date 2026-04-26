"""Seed script — initialize DB and insert sample data."""
import requests

SAMPLE_FFM = """
FFM/8
1/Y87451/27SEP/NKG/B2437
ORD
ULD/PAG20451Y8
871-54322682NKGDEN/T7K202.0MC0.92/CHEMICAL
871-54328470NKGORD/S25K220.4MC1.01T200/CONSOL
871-54334162NKGORD/S3K1518.0MC6.90T7/CONSOL/ELI
ULD/PMC32040Y8
871-54316006NKGORD/S60K858.0MC3.90T127/CONSOL/ELI
871-54316124NKGYYZ/T16K434.0MC1.97/CHEMICAL
ULD/PMC50380Y8
871-54342540NKGORD/S2K180.2MC0.82T24/PLASTIC BOTTLE
871-54350343NKGORD/S67K1163.9MC5.29T153/T-SHIRT
"""

SAMPLE_ULD = """
ULD Certification & Loading Statement
Flight: Y87451 Date: 27SEP From: NKG
1 PAG20766Y8 ORD LD 2,730.0 ELI
2 PAG20782Y8 ORD LD 2,595.0 ELI
3 PMC50436Y8 ORD LD 2,170.0 AFT/ELI
4 PAG20451Y8 ORD LD 1,835.0 ELI
5 PMC31958Y8 ORD LD 1,265.0 ELI
6 PMC32040Y8 ORD Q6 3,220.0 ELI
7 PMC31618Y8 ORD Q6 3,025.0 ELM
8 PMC30587Y8 ORD Q6 2,969.0 ELI
35 PMC31090Y8 ORD W2 3,105.0 ELI
36 PMC50380Y8 ORD W2 2,260.0 AFT/ELI
Total: ORD 111,670.0
"""

SAMPLE_RATE = """
金鹏航空有限责任公司
第46期浦东/南京-阿姆斯特丹航线公布运价通知
10月31日起
航线 累计 重板
NKG-AMS 35.2 26.2 22.2
发布时间：2025年10月27日
"""

API = "http://127.0.0.1:8000"


def ingest(name: str, source_type: str, text: str):
    resp = requests.post(
        f"{API}/api/ingest/text",
        json={"source_name": name, "source_type": source_type, "raw_text": text},
    )
    print(f"  {name}: {resp.status_code} — {resp.json().get('message')}")


if __name__ == "__main__":
    print("Seeding sample data...")
    ingest("sample_ffm", "ffm", SAMPLE_FFM)
    ingest("sample_uld", "uld", SAMPLE_ULD)
    ingest("sample_rate", "rate", SAMPLE_RATE)
    print("Seed complete. API docs: http://127.0.0.1:8000/docs")
