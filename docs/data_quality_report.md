# Data Quality Report: Healthcare Staffing Analytics

## 1. Scope
21 CSV files (1 staffing master, 20 supporting). All were read successfully. The project brief mentions 15 supporting files.

The data covers **nursing homes (skilled nursing facilities)**, not general hospitals. This report uses "facility".

## 2. Staffing master (PBJ_Daily_Nurse_Staffing_Q2_2024.csv)

| Check | Result | Verdict |
|---|---|---|
| Rows | 1,325,324 | 14,564 facilities x 91 days |
| Date range | 2024-04-01 to 2024-06-30 | Complete, no bad dates |
| Days per facility | min 91, max 91 | No gaps |
| Duplicate PROVNUM + WorkDate | 0 | Valid primary key |
| Missing values | 0% in all columns | Pass |
| Negative hours | 0 | Pass |
| Hrs_RN = employee + contract | 0 mismatches | Pass |
| Zero-census rows | 320 | Exclude from per-resident ratios |
| Facilities not in ProviderInfo | 17 | Keep with a left join and flag |
| Encoding | cp1252 | Convert to UTF-8 in Silver |

## 3. Metric definition

CMS total nurse staffing includes RN director of nursing, RN with administrative duties, RN, LPN with administrative duties, LPN, certified nurse aide, medication aide and nurse aide in training. Quarterly hours per resident day = total hours / total census, using only days with residents.
Source: [CMS PBJ methodology](https://data.cms.gov/resources/payroll-based-journal-methodology-0)

- `Hrs_RN` is only the RN job code. It excludes the director of nursing and RN administrators ([CMS PBJ technical specifications](https://data.cms.gov/sites/default/files/2023-06/PBJ_PUF_Documentation_July_2023.pdf)). The project brief describes it as all Registered Nurses.
- Using all eight categories, median daily hours per resident day is **3.69** across facility-days with residents (1,325,004).
- IQR outliers: 9,048 low (0.7%) and 53,968 high (4.1%) facility-days.
- Outliers will be flagged, not deleted. A statistical outlier is not necessarily an error.

## 4. Supporting files

| Finding | Impact | Silver rule |
|---|---|---|
| No fully duplicated rows | None | Still check business keys |
| Footnote columns are mostly or entirely empty | They explain suppressed values, so blanks are normal | Keep only where needed |
| QRP provider `Score`: 95,258 of 711,072 are placeholders (13.4%) | 0% missing overstates completeness | Convert to null, then cast |
| Swing Bed `Score`: 34,355 of 38,064 are placeholders (90.3%) | Too sparse for metrics | Keep in Bronze and Silver only |
| COVID vaccination percentages: 1,041 residents (7.0%) and 962 staff (6.5%) placeholders | Hidden missing values | Convert to null |
| VBP baseline readmission and improvement score: 517 placeholders each (4.8%) | Hidden missing values | Convert to null |
| Footnote, date range and address line 2 placeholders | Blank by design | Convert to null |
| Claims quality scores 20.46% missing | Not every facility has a readmission measure | Report coverage with each result |
| Staff turnover 9.94% missing, RN turnover 16.65% | Partial coverage | Keep null, do not fill |
| Penalty fine and payment denial fields partly empty | Depends on penalty type | Keep null |
| Affiliated entity 33.12% missing | May mean no affiliation | Label "Not reported" |

## 5. Joins

- Key: `PROVNUM` (staffing) = `CMS Certification Number (CCN)` (supporting files). Keep as 6-character text.
- `COUNTY_FIPS` is unique only within a state, so join on state and county together.
- Staffing has 52 states or territories; ProviderInfo has 53.
- Measure files have many rows per facility. Filter or pivot by measure code before joining to avoid multiplying staffing rows.

## 6. Metric feasibility

### Selected
1. Nursing hours per resident day, by facility, state, ownership type and month.
2. Bed occupancy rate: daily census / certified beds.
3. Contract staff share: contract hours / total nursing hours.
4. Staffing versus patient load: facilities with the lowest hours relative to census and to CMS case-mix expected staffing.
5. Staffing versus rehospitalization rate (correlation, not proof of cause).

Optional: weekend staffing gap, staff turnover, fines and substantiated complaints.

### Not available
Length of stay, payroll and cost, revenue, patient satisfaction, shift or time-of-day data, individual nurse records, hospital departments, diagnosis category and overtime. High hours per resident is **not** a measure of overtime.

The brief's overtime and length-of-stay questions therefore cannot be answered. Confirm this with the SME.

## 7. Limitations
- Staffing covers one quarter, so there is no year-long trend.
- Certified beds and quality measures are from the October 2024 release, and measure periods differ from Q2 2024. Confirm each period before comparing.
