from pathlib import Path
import sys

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from analysis import AnalysisConfig, run  # noqa: E402


def test_report_summary_contains_full_record_context() -> None:
    summary = run(AnalysisConfig(), update_project_readme=False)

    assert summary["monitor_mode"] == "monthly_rolling_12_month"
    from source_data import load_source
    from calendar import monthrange
    monthly = load_source().monthly
    latest = monthly.tail(12)
    expected = sum(row.mean_temperature_c * monthrange(row.year, row.month)[1]
                   for row in latest.itertuples()) / sum(latest["days"])
    current = summary["current_window"]
    assert current["end_month"] == latest.iloc[-1]["date"].strftime("%Y-%m-%d")
    assert current["mean_temperature_c"] == pytest.approx(expected)
    assert current["window_count"] == len(monthly) - 11
    assert 1 <= current["rank_warmest"] <= current["window_count"]
    assert summary["archived_august_to_july_report"]["rank_among_august_to_july_periods"] == 1

    warmest = summary["top_rolling_12_month_windows"]
    assert len(warmest) == 10
    assert [w["mean_temperature_c"] for w in warmest] == sorted(
        (w["mean_temperature_c"] for w in warmest), reverse=True)
    if current["rank_warmest"] <= 10:
        assert warmest[current["rank_warmest"] - 1]["period_label"] == current["period_label"]


def test_public_report_is_self_contained() -> None:
    report = (PROJECT_DIR / "README.md").read_text(encoding="utf-8")

    required_sections = [
        "## Executive summary",
        "## Monthly monitor charts",
        "## Refresh history",
        "## Historical trend since records began",
        "## Data source and provenance",
        "## Method in plain English",
        "## Validation and confidence",
        "## Limitations",
        "## Reproduce the report",
    ]
    for section in required_sections:
        assert section in report


def test_readme_has_machine_managed_chart_preview_markers() -> None:
    report = (PROJECT_DIR / "README.md").read_text(encoding="utf-8")

    assert "<!-- BEGIN CHART PREVIEW NOTE -->" in report
    assert "<!-- END CHART PREVIEW NOTE -->" in report
    assert "<!-- END LINE CHART PREVIEWS -->" in report


def test_snapshot_captures_current_live_outputs(tmp_path, monkeypatch) -> None:
    import snapshot_run as snapshot_module
    monkeypatch.setattr(snapshot_module, "RUNS_DIR", tmp_path)
    monkeypatch.setattr(snapshot_module, "INDEX_PATH", tmp_path / "index.json")
    from snapshot_run import latest_run_matches_live, snapshot_run

    snapshot_run(refreshed_at="2099-01-01T00:00:00Z")
    assert latest_run_matches_live()


def test_full_record_graph_contains_trend_context() -> None:
    run(AnalysisConfig(), update_project_readme=False)
    from monthly_monitor import run as run_monthly_monitor

    run_monthly_monitor()
    svg = (
        PROJECT_DIR
        / "figures/wales_rolling_12_month_temperature_history.svg"
    ).read_text(encoding="utf-8")

    assert "rolling 12-month" in svg.lower()
    assert "Trailing 10-window average" in svg
    assert "Derived 1991–2020 reference" in svg
    assert "Previous high" in svg
