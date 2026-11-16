"""The smoke script's command line: --help and a missing database make no model call."""

import importlib.util
from pathlib import Path

import pytest
from clickhouse_connect.driver.exceptions import OperationalError

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke_tool_call.py"
spec = importlib.util.spec_from_file_location("smoke_tool_call", SCRIPT)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


@pytest.fixture
def no_model(monkeypatch):
    """Fail the test if the script builds a model client."""
    def refuse(*args, **kwargs):
        raise AssertionError("the script tried to create a model client")
    monkeypatch.setattr(smoke.openai, "OpenAI", refuse)


def test_help_makes_no_model_or_database_call(no_model, monkeypatch, capsys):
    def no_db():
        raise AssertionError("the script contacted ClickHouse")
    monkeypatch.setattr(smoke, "get_client", no_db)
    with pytest.raises(SystemExit) as exc:
        smoke.main(["--help"])
    assert exc.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "usage: smoke_tool_call.py" in out and "paid model calls" in out


def test_unreachable_database_stops_before_any_model_call(no_model, monkeypatch, capsys):
    def down():
        raise OperationalError("Error HTTPConnectionPool(host='localhost', port=8123)")
    monkeypatch.setattr(smoke, "get_client", down)
    assert smoke.main([]) == 2
    err = capsys.readouterr().err
    assert "can't reach ClickHouse" in err and "Traceback" not in err
