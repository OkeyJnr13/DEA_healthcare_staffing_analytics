# Solution Design: Healthcare Staffing Analytics

Status: **Draft for SME review**

## 1. Objective
Give management one view of nurse staffing, patient load and quality across nursing home facilities. The source files describe skilled nursing facilities, not general hospitals.

## 2. Source and scope
- Source: 21 CSV files in Google Drive (1 daily staffing file, 20 supporting files).
- The staffing file has 1,325,324 rows: 14,564 facilities x 91 days (April to June 2024).
- Loading: batch, incremental, checked once a day.
- Constraint: AWS services only for the pipeline. Google Drive is the external source.
- Data quality findings: see `data_quality_report.md`.

## 3. Architecture

![Pipeline architecture]
(DEA_healthcare_staffing_analytics/docs/architecture/pipeline_architecture.png)

1. EventBridge Scheduler starts a Step Functions workflow daily.
2. A Lambda function lists the Drive folder and compares file ID and checksum with the DynamoDB manifest.
3. New or changed files are streamed unchanged into S3 Bronze. If there are none, the workflow ends.
4. A Glue job cleans them into Silver.
5. A second Glue job builds the Gold star schema.
6. Gold is loaded into Redshift Serverless.
7. Streamlit reads from Redshift.

Failures are logged in CloudWatch and sent by SNS.

## 4. Medallion layers

| Layer | Content | Rules |
|---|---|---|
| Bronze | Original CSV files | Never edited. Path: `bronze/<dataset>/load_id=<UTC timestamp>/<file>` |
| Silver | Parquet, one table per source | UTF-8, snake_case names, CCN as text, typed columns, placeholders to null, latest row per business key. Failed rows go to `quarantine/` |
| Gold | Star schema | Modelled for the dashboard questions |

Dataset names drop date suffixes (such as `_Oct2024`), so a new release loads into the same table.

### Incremental and rerun behaviour
- The manifest is marked "ingested" only after the upload succeeds, and "processed" only after Gold loads. Failed work is retried.
- Silver keeps the latest version by key, for example `provnum` + `work_date`, so reloading a file does not duplicate rows.
- Outliers are flagged, not removed.

### Gold model

| Table | Grain |
|---|---|
| `dim_facility` | One row per CCN (name, state, county, ownership type, certified beds). Latest values overwrite (SCD1) |
| `dim_date` | One row per date |
| `fact_daily_staffing` | One row per facility per day: census and hours by role, employee and contract |
| `fact_quality_measure` | One row per facility, measure and measure period |

Ratios are calculated as total hours / total census at query time. Averaging daily ratios would give small and large days equal weight. Rows with zero census are left out of per-resident ratios.

## 5. Why each technology

| Choice | Why | Pros | Cons | Alternative not chosen |
|---|---|---|---|---|
| Lambda (ingestion) | Glue lists no built-in Google Drive connection | No servers, Python, low cost for a short daily task | 30-minute and 10 GB memory limits; custom code to maintain | Glue Python Shell job: fits longer runs, but 1-minute billing minimum per run |
| EventBridge Scheduler | Daily batch is enough | Simple and serverless | Not real time | Drive push notifications: more moving parts |
| DynamoDB manifest | Remembers what was loaded | Fast key lookup, serverless | One more resource | S3 JSON file: simpler but unsafe with concurrent runs |
| S3 (data lake) | Stores all three layers | Durable, cheap, separate from compute | Needs naming and lifecycle rules | Loading straight to the warehouse: loses raw history |
| Parquet | Column format for Silver and Gold | Compressed, typed, less data read | Not readable in a text editor | CSV: larger and untyped |
| Glue Spark and Data Catalog | Managed transformations and table metadata | Scales, serverless, common in interviews | Spark is more than this data volume needs; 2 DPU minimum and slower start | pandas on Lambda or Glue Python Shell: cheaper, less scalable |
| Step Functions | Orders steps and retries failures | Visual run history, built-in error handling | State language to learn | Amazon MWAA (Airflow): powerful, but an always-on environment |
| Redshift Serverless | The brief asks for a data warehouse | SQL warehouse, no charge for compute when idle | Costs more than Athena for light use | Athena only: cheaper and simpler, but not a warehouse |
| Athena | Check Silver data without loading it | No setup, pay per data scanned | Not the dashboard store | Redshift Spectrum |
| Streamlit on ECS Express Mode | Python dashboard with a managed URL | HTTPS and scaling are set up for you | Needs a container; load balancer and task cost money while running | App Runner: closed to new customers. EC2: more to maintain |
| Secrets Manager | Holds Google credentials | No secrets in code or GitHub | Small monthly cost | Parameter Store: cheaper, fewer rotation features |

## 6. Overall trade-offs
**Pros:** serverless data processing, raw history kept, safe reruns, each layer can be rebuilt from the one before it.

**Cons:** many services to configure, custom Drive code, daily freshness only, and more capacity than one quarter of data requires.

## 7. Security and cost
- Separate least-privilege IAM role for each service; S3 public access blocked and encryption on.
- A Google service account with read-only access to the source folder only.
- The dashboard URL is public by default. Add access control or stop the service after demos.
- List prices (US East, check your region): Glue 5.x Spark USD 0.44 per DPU-hour ([Glue pricing](https://aws.amazon.com/glue/pricing/)); Redshift Serverless from USD 1.50 per active hour ([Redshift pricing](https://aws.amazon.com/redshift/pricing/)); Athena SQL USD 5 per TB scanned ([Athena pricing](https://aws.amazon.com/athena/pricing/)).
- Set an AWS Budgets alert and a Redshift maximum RPU-hours limit before the first run.

References: [Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html), [Glue connections](https://docs.aws.amazon.com/glue/latest/dg/available-connections.html), [App Runner availability](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html), [ECS Express Mode](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-overview.html).

## 8. Metrics
1. Nursing hours per resident day (facility, state, ownership type, month)
2. Bed occupancy rate (census / certified beds)
3. Contract staff share
4. Lowest staffing relative to patient load
5. Staffing compared with rehospitalization rate (correlation only; time periods differ)

Not available: overtime, length of stay, payroll, revenue, satisfaction, shift and department data.

## 9. Questions for the SME
1. Is it correct to treat "hospital" in the brief as these nursing homes?
2. Can overtime and length-of-stay questions be marked as not answerable?
3. Is Redshift Serverless wanted, or is Athena alone acceptable?
4. Is a daily schedule frequent enough?

## 10. Approval

| SME name | Decision | Comments | Date |
|---|---|---|---|
| | | | |
