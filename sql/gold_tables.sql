-- One table per gold folder, partitioned by the day the Glue job processed.

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_event_type_daily (
  event_type string,
  event_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/event_type_daily/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_event_type_hourly (
  event_hour_ts timestamp,
  event_type string,
  event_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/event_type_hourly/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_push_user_daily (
  actor_login string,
  push_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/push_user_daily/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_push_user_hourly (
  event_hour_ts timestamp,
  actor_login string,
  push_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/push_user_hourly/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_pr_org_daily (
  org_login string,
  pr_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/pr_org_daily/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_pr_org_hourly (
  event_hour_ts timestamp,
  org_login string,
  pr_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/pr_org_hourly/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_pr_repo_daily (
  repo_name string,
  pr_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/pr_repo_daily/';

CREATE EXTERNAL TABLE IF NOT EXISTS github_analytics.gold_pr_repo_hourly (
  event_hour_ts timestamp,
  repo_name string,
  pr_count bigint
)
PARTITIONED BY (event_day date)
STORED AS PARQUET
LOCATION 's3://<your_bucket_here>/gold/pr_repo_hourly/';

MSCK REPAIR TABLE github_analytics.gold_event_type_daily;
MSCK REPAIR TABLE github_analytics.gold_event_type_hourly;
MSCK REPAIR TABLE github_analytics.gold_push_user_daily;
MSCK REPAIR TABLE github_analytics.gold_push_user_hourly;
MSCK REPAIR TABLE github_analytics.gold_pr_org_daily;
MSCK REPAIR TABLE github_analytics.gold_pr_org_hourly;
MSCK REPAIR TABLE github_analytics.gold_pr_repo_daily;
MSCK REPAIR TABLE github_analytics.gold_pr_repo_hourly;
