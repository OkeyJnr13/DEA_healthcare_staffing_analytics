"""Profile the source files: missing values, duplicates, keys and outliers."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "profiling"
OUT.mkdir(parents=True, exist_ok=True)

MASTER = "PBJ_Daily_Nurse_Staffing_Q2_2024.csv"
CCN = "CMS Certification Number (CCN)"
ID_TYPES = {"PROVNUM": str, "COUNTY_FIPS": str, CCN: str}


def read(path):
    try:
        return pd.read_csv(path, dtype=ID_TYPES, low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(path, dtype=ID_TYPES, low_memory=False,
                           encoding="cp1252")


columns, files = [], []
for path in sorted(RAW.glob("*.csv")):
    print("Profiling", path.name)
    df = read(path)
    files.append({"file": path.name, "rows": len(df),
                  "duplicate_rows": int(df.duplicated().sum()),
                  "has_provider_id": CCN in df or "PROVNUM" in df})
    for col in df.columns:
        columns.append({"file": path.name, "column": col,
                        "dtype": str(df[col].dtype),
                        "missing_pct": round(df[col].isna().mean() * 100, 2),
                        "unique_values": df[col].nunique()})

files = pd.DataFrame(files)
columns = pd.DataFrame(columns)
files.to_csv(OUT / "file_summary.csv", index=False)
columns.to_csv(OUT / "column_profile.csv", index=False)

# Chart: the 20 columns with the most missing values
top = columns[columns.missing_pct > 0].nlargest(20, "missing_pct")
if not top.empty:
    labels = [f"{f[:25]} | {c[:35]}" for f, c in zip(top.file, top.column)]
    plt.figure(figsize=(12, 8))
    plt.barh(labels, top.missing_pct)
    plt.gca().invert_yaxis()
    plt.xlabel("Missing values (%)")
    plt.title("Top columns by missing values")
    plt.tight_layout()
    plt.savefig(OUT / "missing_values.png", dpi=150)
    plt.close()

# Checks on the staffing file
m = read(RAW / MASTER)
dates = pd.to_datetime(m.WorkDate.astype(str), format="%Y%m%d", errors="coerce")
hours = m[["Hrs_RNDON", "Hrs_RNadmin", "Hrs_RN", "Hrs_LPNadmin",
           "Hrs_LPN", "Hrs_CNA", "Hrs_NAtrn", "Hrs_MedAide"]].sum(axis=1)
hprd = (hours / m.MDScensus.where(m.MDScensus > 0)).dropna()
q1, q3 = hprd.quantile([0.25, 0.75])
low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
days = m.groupby("PROVNUM").WorkDate.nunique()

checks = {
    "facilities": m.PROVNUM.nunique(),
    "first_date": dates.min().date(),
    "last_date": dates.max().date(),
    "bad_dates": int(dates.isna().sum()),
    "duplicate_provnum_workdate": int(m.duplicated(["PROVNUM", "WorkDate"]).sum()),
    "min_days_per_facility": int(days.min()),
    "max_days_per_facility": int(days.max()),
    "zero_census_rows": int((m.MDScensus == 0).sum()),
    "negative_hour_values": int((m.filter(like="Hrs_") < 0).sum().sum()),
    "rn_total_mismatch_rows": int(
        ((m.Hrs_RN - m.Hrs_RN_emp - m.Hrs_RN_ctr).abs() > 0.01).sum()),
    "median_hprd": round(float(hprd.median()), 2),
    "low_hprd_outliers": int((hprd < low).sum()),
    "high_hprd_outliers": int((hprd > high).sum()),
}

provider_file = RAW / "NH_ProviderInfo_Oct2024.csv"
if provider_file.exists():
    ids = set(read(provider_file)[CCN])
    checks["facilities_not_in_provider_info"] = len(set(m.PROVNUM) - ids)

result = pd.Series(checks, name="value")
result.to_csv(OUT / "staffing_checks.csv", index_label="check")

plt.figure(figsize=(10, 5))
plt.hist(hprd.clip(upper=12), bins=60)
plt.xlabel("Nursing hours per patient per day (values above 12 grouped at 12)")
plt.ylabel("Facility-days")
plt.tight_layout()
plt.savefig(OUT / "hprd_histogram.png", dpi=150)

print("\n", files.to_string(index=False), sep="")
print("\n", result.to_string(), sep="")

PLACEHOLDERS = ["Not Available", "-", "--", "---", "N/A", " "]
found = []
for path in sorted(RAW.glob("*.csv")):
    df = read(path)
    for col in df.select_dtypes("object"):
        count = int(df[col].isin(PLACEHOLDERS).sum())
        if count:
            found.append({"file": path.name, "column": col, "count": count})
pd.DataFrame(found).to_csv(OUT / "placeholders.csv", index=False)
print(pd.DataFrame(found).to_string(index=False))