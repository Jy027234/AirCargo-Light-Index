"""Batch parse all raw data files and ingest via API with Qwen LLM."""
import os
import sys
import glob
import requests

API_BASE = "http://localhost:8000/api"
DATA_DIR = r"E:\IT\货运指数计算\原始数据表"


def list_files():
    files = []
    for f in glob.glob(os.path.join(DATA_DIR, "*")):
        name = os.path.basename(f)
        ext = os.path.splitext(name)[1].lower()
        if ext in (".docx", ".doc", ".pdf", ".xlsx", ".xls", ".csv", ".txt"):
            files.append((name, f))
    return sorted(files)


def upload_file(name: str, path: str):
    """Upload a file to the ingest/file endpoint."""
    with open(path, "rb") as f:
        files = {"file": (name, f)}
        data = {"source_type": "mixed"}
        resp = requests.post(f"{API_BASE}/ingest/file", files=files, data=data, timeout=300)
    return resp.json()


def main():
    files = list_files()
    print(f"Found {len(files)} files to process:\n")
    for name, path in files:
        print(f"  - {name}")

    print("\n" + "=" * 60)
    results = []
    for name, path in files:
        print(f"\n[Processing] {name}")
        try:
            result = upload_file(name, path)
            results.append({"name": name, "result": result})
            print(f"  Status: {'OK' if result.get('success') else 'FAIL'}")
            print(f"  Message: {result.get('message', 'N/A')}")
            print(f"  Facts created: {result.get('facts_created', 0)}")
            print(f"  Raw input ID: {result.get('raw_input_id', 'N/A')}")
        except Exception as e:
            results.append({"name": name, "error": str(e)})
            print(f"  ERROR: {e}")

    print("\n" + "=" * 60)
    print("\nSUMMARY:")
    total_facts = sum(r["result"].get("facts_created", 0) for r in results if "result" in r)
    success_count = sum(1 for r in results if "result" in r and r["result"].get("success"))
    print(f"  Files processed: {len(results)}")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {len(results) - success_count}")
    print(f"  Total facts created: {total_facts}")

    # Show governance stats
    print("\n  Governance stats:")
    try:
        stats = requests.get(f"{API_BASE}/governance/stats", timeout=10).json()
        print(f"    Total jobs: {stats.get('total_jobs', 0)}")
        print(f"    Pending review: {stats.get('pending_review', 0)}")
        print(f"    Approved: {stats.get('approved', 0)}")
        print(f"    Avg confidence: {stats.get('avg_confidence', 0)}")
    except Exception as e:
        print(f"    Could not fetch stats: {e}")

    return results


if __name__ == "__main__":
    main()
