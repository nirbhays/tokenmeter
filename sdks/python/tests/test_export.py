"""Exercise the SDK CLI against a synthetic dashboard response."""

import csv
import io
import json

import httpx
import pytest
from tokenmeter.cli import COLUMNS, main

RECORD = {
    "id": "req-1",
    "timestamp": "2026-09-01T12:00:00",
    "provider": "openai",
    "requested_model": 'large, "preview"\nmodel\rtest',
    "routed_model": "gpt-4.1",
    "prompt_tokens": 100,
    "completion_tokens": 15,
    "total_tokens": 115,
    "cost_usd": 0.00032,
    "status": "success",
    "cached": False,
    "stream": False,
    "api_key_id": "private-key",
    "error_message": "private-error",
    "request_metadata": {"prompt": "private-prompt"},
}


@pytest.fixture
def dashboard(monkeypatch):
    payload = {"summary": {"total_requests": 1}, "top_requests": [RECORD]}
    requests = []

    def send(self, request, **kwargs):
        requests.append(request)
        return httpx.Response(200, json=payload, request=request)

    monkeypatch.setenv("TOKENMETER_API_KEY", "test-key")
    monkeypatch.setenv("TOKENMETER_BASE_URL", "http://testserver")
    monkeypatch.setattr(httpx.Client, "send", send)
    return payload, requests


def test_json_export_filters_and_privacy(dashboard, capsys):
    _, requests = dashboard
    main(["export", "--format", "json", "--team", "R&D", "--period", "7d"])
    (request,) = requests
    assert request.url.path == "/api/dashboard/overview"
    assert request.headers["Authorization"] == "Bearer test-key"
    assert dict(request.url.params) == {"team": "R&D", "period": "7d"}
    output = capsys.readouterr().out
    assert "private" not in output
    assert json.loads(output) == [{name: RECORD[name] for name in COLUMNS}]


def test_csv_escaping_and_default_period(dashboard, capsys):
    payload, requests = dashboard
    payload["top_requests"] = [{**RECORD, "routed_model": "=1+1"}]
    main(["export", "--format", "csv"])
    assert dict(requests[0].url.params) == {"period": "24h"}
    output = capsys.readouterr().out
    assert "private" not in output
    (row,) = csv.DictReader(io.StringIO(output))
    assert row["requested_model"] == RECORD["requested_model"]
    assert row["routed_model"] == "'=1+1"
    assert row["cost_usd"] == "0.00032"


def test_empty_report(dashboard, capsys):
    payload, _ = dashboard
    payload.update(summary={"total_requests": 0}, top_requests=[])
    main(["export", "--format", "csv"])
    assert list(csv.reader(io.StringIO(capsys.readouterr().out))) == [list(COLUMNS)]
    main(["export", "--format", "json"])
    assert json.loads(capsys.readouterr().out) == []


def test_no_partial_export(dashboard, capsys):
    payload, _ = dashboard
    payload["summary"]["total_requests"] = 101
    with pytest.raises(SystemExit):
        main(["export", "--format", "json"])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "1 of 101 requests" in captured.err


def test_invalid_record_does_not_leave_a_partial_file(dashboard, capsys):
    payload, _ = dashboard
    payload["top_requests"].append({"id": "incomplete"})
    payload["summary"]["total_requests"] = 2
    with pytest.raises(SystemExit):
        main(["export", "--format", "csv"])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Invalid dashboard response" in captured.err


def test_no_provider_key_fallback(monkeypatch, dashboard, capsys):
    _, requests = dashboard
    monkeypatch.delenv("TOKENMETER_API_KEY")
    monkeypatch.setenv("OPENAI_API_KEY", "provider-key")
    with pytest.raises(SystemExit):
        main(["export", "--format", "csv"])
    assert not requests
    assert "provider-key" not in capsys.readouterr().err
