import gzip
import json
import sys
from pathlib import Path

import pytest

pq = pytest.importorskip("pyarrow.parquet")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingestion"))

from bronze_writer import write_bronze_parquet  # noqa: E402


def test_duplicates_and_broken_lines_are_skipped(tmp_path):
    event = {"id": "1", "type": "PushEvent", "repo": {"id": "7", "name": "acme/app"},
             "actor": {"login": "alice"}, "created_at": "2026-01-01T00:00:00Z"}
    lines = [json.dumps(event), json.dumps(event), "not json", json.dumps({**event, "id": "2"})]
    source = tmp_path / "2026-01-01-0.json.gz"
    with gzip.open(source, "wt") as handle:
        handle.write("\n".join(lines))

    stats = write_bronze_parquet(str(source), str(tmp_path / "out.parquet"))
    rows = pq.read_table(stats["output_file"]).to_pylist()

    assert (stats["rows_written"], stats["duplicates"]) == (2, 1)
    assert rows[0]["repo_owner"] == "acme"
    assert rows[0]["repo_id"] == 7
