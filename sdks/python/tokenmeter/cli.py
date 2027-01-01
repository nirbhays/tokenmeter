"""Export request accounting from the TokenMeter dashboard."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Any

import httpx

from tokenmeter.client import TokenMeterClient

# Never forward the raw dashboard rows: they can include metadata and error text.
COLUMNS = (
    "id",
    "timestamp",
    "provider",
    "requested_model",
    "routed_model",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "cost_usd",
    "status",
    "cached",
    "stream",
)


def _csv_value(value: Any) -> Any:
    """Protect spreadsheet users from formula-like text without modifying JSON."""
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\n", "\r"))
    ):
        return "'" + value
    return value


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="tokenmeter")
    commands = parser.add_subparsers(required=True)
    export = commands.add_parser("export", help="Write dashboard requests to stdout")
    export.add_argument("--format", choices=("csv", "json"), required=True)
    export.add_argument("--period", choices=("1h", "24h", "7d", "30d", "90d"), default="24h")
    for name in ("team", "feature", "model", "provider"):
        export.add_argument("--" + name)
    args = parser.parse_args(argv)

    # A dashboard export must not fall back to sending a provider's OPENAI_API_KEY.
    key = os.environ.get("TOKENMETER_API_KEY", "").strip()
    if not key:
        parser.error("Set TOKENMETER_API_KEY for your TokenMeter dashboard")
    params = {k: v for k, v in vars(args).items() if k != "format" and v is not None}
    try:
        with TokenMeterClient(api_key=key) as client:
            data = client._request("GET", "/api/dashboard/overview", params=params).json()
        records = data["top_requests"]
        total = data["summary"]["total_requests"]
        if len(records) != total:
            parser.error(
                f"Dashboard returned {len(records)} of {total} requests. "
                "Choose a shorter --period or filter by team, feature, model or provider."
            )
        rows = [{name: record[name] for name in COLUMNS} for record in records]
    except httpx.HTTPStatusError as exc:
        parser.error(f"Dashboard returned HTTP {exc.response.status_code}")
    except httpx.HTTPError:
        parser.error("Cannot reach the dashboard. Check TOKENMETER_BASE_URL")
    except (ValueError, TypeError, KeyError):
        parser.error("Invalid dashboard response")

    if args.format == "json":
        json.dump(rows, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        writer = csv.writer(sys.stdout, lineterminator="\n", quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow(_csv_value(row[name]) for name in COLUMNS)
