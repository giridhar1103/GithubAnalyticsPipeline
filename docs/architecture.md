# Architecture

```mermaid
flowchart LR
  A[GHArchive] --> B[Prefect]
  B --> C[(S3 bronze)]
  C --> D[Glue: clean]
  D --> E[(S3 silver)]
  E --> F[Glue: aggregate]
  F --> G[(S3 gold)]
  C & E & G --> H[Athena]
  G --> I[DuckDB cache]
  I --> J[FastAPI on EC2]
  J --> K[Load balancer]
  K --> L[Dashboard]
```

## Ingestion

Code: [`ingestion/prefect_flow.py`](../ingestion/prefect_flow.py), [`ingestion/bronze_writer.py`](../ingestion/bronze_writer.py)

The flow is scheduled every 15 minutes and looks at the last six complete hours, in UTC. For each hour it:

1. Skips the hour if `_SUCCESS` is already in S3.
2. Waits up to an hour for GHArchive to publish the file, checking every minute.
3. Downloads the gzip file, with three retries.
4. Converts it to Parquet.
5. Uploads the raw file and the Parquet, then writes `_SUCCESS` with the row count.

`_SUCCESS` is always last. A run that dies partway leaves no marker, so the next run does that hour again.

The writer reads the gzip line by line and writes 5,000 rows at a time, so memory use stays low. It drops repeated event IDs within the hour and skips lines that are not valid JSON. To load older data, pass `start_from`. It can go back 150 days.

## Data lake

One bucket, with versioning on:

| Prefix | Content | Partition |
| --- | --- | --- |
| `raw/gharchive/` | Original gzip files, deleted after 14 days | `date`, `hour` |
| `bronze/gharchive/` | One zstd Parquet file per hour | `date`, `hour` |
| `silver/events/` | Clean events | `event_day` |
| `gold/<table>/` | Aggregates | `event_day` |
| `duckdb/` | Cache file that a new API server downloads at first boot | none |
| `jobs/` | Glue scripts | none |

### Bronze columns

| Group | Columns |
| --- | --- |
| Event | `event_id`, `event_type`, `created_at` |
| Repository | `repo_id`, `repo_name`, `repo_owner`, `repo_language`, `repo_created_at` |
| Organization | `org_id`, `org_login` |
| Actor | `actor_id`, `actor_login`, `actor_type` |
| Payload | `payload_size`, `payload_distinct_size`, `payload_ref`, `payload_action`, `pr_user_login`, `watch_action` |
| Lineage | `ingest_ts`, `source_file` |

`repo_language` and `repo_created_at` are kept in the schema, but the GitHub events feed does not include them, so they are null. Language metrics would need a second source such as the GitHub API.

## Transformation

Both Glue jobs take a bucket and a `PROCESS_DATE`, and run on two G.1X workers.

**Bronze to silver** ([code](../glue_jobs/bronze_to_silver.py)) parses `created_at`, adds `event_day`, `event_hour_ts` and `is_bot`, removes rows without an ID, type or valid time, and drops duplicate IDs across the whole day.

**Silver to gold** ([code](../glue_jobs/silver_to_gold.py)) writes eight tables:

| Table | One row per | Measure |
| --- | --- | --- |
| `event_type_daily`, `event_type_hourly` | event type | `event_count` |
| `push_user_daily`, `push_user_hourly` | user, without bots | `push_count` |
| `pr_org_daily`, `pr_org_hourly` | organization | `pr_count` |
| `pr_repo_daily`, `pr_repo_hourly` | repository | `pr_count` |

Each run overwrites only its own day, so any day can be run again safely.

`pr_count` counts pull request events. Opening and closing one pull request adds two.

## Athena

[`sql/`](../sql) defines tables over all three layers, 30-day leaderboard views, and data quality queries. One of those compares silver and gold totals for a day. The difference should be zero.

## Serving

[`scripts/build_dashboard_cache.py`](../scripts/build_dashboard_cache.py) reads gold from S3 into a new DuckDB file, stops if any table is empty, then moves the file into place.

The API opens the file read-only for each request, so it picks up a new cache without a restart. It chooses tables by time range:

| Preset | Table | Counted back from |
| --- | --- | --- |
| `1h`, `4h`, `24h` | hourly | the newest hour in the data |
| `7d`, `30d` | daily | the current time |
| `max` | daily | everything available |

Short ranges follow the data, not the clock, so a late feed does not make them look empty.

## Infrastructure

| Terraform module | Creates |
| --- | --- |
| `data_lake` | S3 bucket, versioning, lifecycle rules |
| `iam` | Roles for Glue and EC2, instance profile |
| `glue` | Data Catalog database and both jobs |
| `api_ec2` | Ubuntu server with Docker and Nginx, security group |
| `alb` | Load balancer, target group with a `/health` check |
| `monitoring` | Log groups kept for 30 days, API error alarm |

## CI

| Workflow | Runs when | Does |
| --- | --- | --- |
| `api-ci` | API, ingestion or tests change | Runs the tests |
| `docker-build` | API changes | Builds the image, and pushes it to ECR if AWS is set up |
| `terraform` | Infrastructure changes | Checks formatting and validates |

To push images, set the repository variables `AWS_ACCOUNT_ID` and `AWS_ROLE_ARN`. The role is assumed through GitHub's OIDC login, so no AWS keys are stored.

## Not built yet

- The Glue jobs and the cache refresh are started by hand. A Glue trigger or a second Prefect flow would schedule them.
- The load balancer serves HTTP. HTTPS needs a certificate and a second listener.
- The error alarm watches a custom metric, `API5xxCount`, that the API does not send yet.
- Terraform state is local. A team would keep it in S3 with locking.
