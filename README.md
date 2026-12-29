# GitHub Analytics Pipeline

[![api-ci](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/api-ci.yml/badge.svg)](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/api-ci.yml)
[![docker-build](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/docker-build.yml/badge.svg)](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/docker-build.yml)
[![terraform](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/terraform.yml/badge.svg)](https://github.com/giridhar1103/GithubAnalyticsPipeline/actions/workflows/terraform.yml)

A data platform on AWS that turns the public GitHub event stream into analytics tables and a fast API.

[GHArchive](https://www.gharchive.org) publishes every public GitHub event as one compressed file per hour. This project loads those files into an S3 data lake, cleans and aggregates them with Glue, and serves the results through FastAPI. It answers questions like:

- How many events happened in the last day, week or month, and of what kind?
- Who pushes the most code?
- Which organizations and repositories get the most pull request activity?

There is no hosted demo. The code, infrastructure and docs are all here.

## Architecture

![Data flow from GHArchive to the dashboard](images/github_analytics_Architecture.png)

| Step | Service | What it does |
| --- | --- | --- |
| Ingest | Prefect | Finds missing hours, downloads them and writes Parquet to S3 |
| Bronze | S3 | One Parquet file per hour, close to the source |
| Silver | Glue PySpark | Parsed timestamps, unique events, bot flag |
| Gold | Glue PySpark | Eight small tables shaped for the dashboard |
| Explore | Athena | SQL over the lake for checks and one-off questions |
| Serve | DuckDB and FastAPI | A local copy of gold behind a REST API |
| Run | EC2, Nginx, load balancer | The API in Docker, open to the web |

Terraform creates the AWS resources, GitHub Actions tests and builds, and CloudWatch holds the log groups and an alarm.

<details>
<summary>Deployment and monitoring diagram</summary>

![CI/CD, Terraform and monitoring](images/devops.png)

![Legend](images/legend.png)

</details>

## Design choices

**Bronze can be replayed.** If the cleaning or metric logic changes, silver and gold are rebuilt from bronze without downloading anything again.

**Each hour is loaded once.** A `_SUCCESS` file is written after the Parquet upload. A retry skips finished hours and redoes unfinished ones.

**Athena and DuckDB do different jobs.** Athena suits large scans and checks, and charges for data read. A dashboard sends many small requests, so the API reads a local DuckDB file instead.

**The API never sees half a build.** The cache is built in a separate file, checked for empty tables and then moved into place.

**The frontend only knows the API.** S3 paths, table names and SQL stay on the server.

## API

| Endpoint | Returns |
| --- | --- |
| `GET /health` | Whether the database opens |
| `GET /api/gh/summary` | Total events |
| `GET /api/gh/event-types` | Events by type |
| `GET /api/gh/event-types-daily` | Events by type over time |
| `GET /api/gh/top-push-users` | Users ranked by pushes |
| `GET /api/gh/top-pr-orgs` | Organizations ranked by pull request events |
| `GET /api/gh/top-pr-repos` | Repositories ranked by pull request events |

Every `/api/gh` endpoint takes `preset`: `1h`, `4h`, `24h`, `7d`, `30d` or `max`. The rankings also take `limit`, from 1 to 50.

```bash
curl "http://localhost:8000/api/gh/top-pr-repos?preset=7d&limit=5"
```

## Repository layout

```text
ingestion/    Prefect flow and Parquet writer
glue_jobs/    PySpark jobs: bronze to silver, silver to gold
sql/          Athena tables, views and data quality checks
scripts/      Builds the DuckDB cache from gold
api/          FastAPI service and Dockerfile
infra/        Terraform modules and the prod environment
tests/        API and ingestion tests
docs/         Architecture, deployment, operations, metrics
```

## Run the tests

You need Python 3.12. No AWS account is required.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r api/requirements.txt pytest httpx pyarrow==18.1.0
pytest tests
```

## Deploy

The short version is below. The [deployment guide](docs/deployment.md) has every step.

```bash
cd infra/envs/prod
terraform init
terraform apply \
  -var="api_image=<aws_account_id>.dkr.ecr.us-east-1.amazonaws.com/github-analytics-api:latest" \
  -var="frontend_origins=https://<your_frontend_domain_here>"
```

This creates resources that cost money. EC2 and the load balancer charge by the hour, Glue by job run time, and Athena by data scanned. For a trial, load a few days of data and run `terraform destroy` afterwards.

## Docs

- [Architecture](docs/architecture.md): each layer in detail, with table schemas
- [Deployment guide](docs/deployment.md)
- [Operations runbook](docs/operations.md)
- [Data quality](docs/data_quality.md)
- [Metrics catalog](docs/metrics_catalog.md)

---

Built by **Giridhar Achuthananda** · [giriworks.com](https://giriworks.com)
