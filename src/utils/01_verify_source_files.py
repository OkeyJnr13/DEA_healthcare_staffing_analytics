"""Check that all source files are present and readable."""
import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "docs" / "file_integrity_report.csv"
MASTER = "PBJ_Daily_Nurse_Staffing_Q2_2024.csv"
EXPECTED_FILES = 21


def check(path):
    result = {"file": path.name, "size_bytes": path.stat().st_size,
              "md5": hashlib.md5(path.read_bytes()).hexdigest()}
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(path, encoding=encoding, low_memory=False)
            result.update(rows=len(df), columns=df.shape[1],
                          encoding=encoding, status="OK")
            if path.name == MASTER and df.shape[1] != 33:
                result["status"] = "CHECK: expected 33 columns"
            return result
        except UnicodeDecodeError:
            continue
        except Exception as error:
            result["status"] = f"FAILED: {error}"
            return result


files = sorted(p for p in RAW.iterdir() if p.suffix.lower() == ".csv")
report = pd.DataFrame([check(p) for p in files])
REPORT.parent.mkdir(exist_ok=True)
report.to_csv(REPORT, index=False)

print(report.drop(columns="md5", errors="ignore").to_string(index=False))
print(f"\nFiles found: {len(files)} of {EXPECTED_FILES}")
if MASTER not in [p.name for p in files]:
    print(f"Missing master file: {MASTER}")
if files and report["md5"].duplicated().any():
    print("Warning: some files have identical content")