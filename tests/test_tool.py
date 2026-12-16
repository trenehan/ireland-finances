"""The personal tool's JavaScript tax engine must agree with the Python engine, and the page must be built from data."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from irefin import taxengine as te
from irefin import tool

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")

SALARIES = [0, 5_000, 12_000, 20_000, 28_000, 35_000, 45_000, 60_000, 75_000, 100_000, 130_000, 180_000, 300_000]


@pytest.fixture(scope="module")
def data():
    return tool.build_data()


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_js_engine_matches_python_for_every_year_and_salary(data, tmp_path):
    rules = te.load_rules()
    cases = [[int(y), float(g)] for y in rules.index for g in SALARIES]
    (tmp_path / "data.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    out = subprocess.run([NODE, str(ROOT / "tests" / "parity_check.js"), str(ROOT / "src" / "irefin" / "static" / "engine.js"), str(tmp_path / "data.json"), str(tmp_path / "cases.json")],
                         capture_output=True, text=True, check=True).stdout
    res = json.loads(out)["results"]
    assert len(res) == len(cases) and len(cases) > 300
    lev = te.load_levies()
    for (year, gross), js in zip(cases, res):
        py = te.compute(float(gross), year, rules, lev)
        assert js["complete"] == py.complete, (year, gross)
        assert js["income_tax"] == pytest.approx(py.income_tax, abs=1e-6), (year, gross)
        if py.complete:
            assert js["usc"] == pytest.approx(py.usc or 0.0, abs=1e-6), (year, gross)
            assert js["prsi"] == pytest.approx(py.prsi, abs=1e-6), (year, gross)
            assert js["levies"] == pytest.approx(py.levies, abs=1e-6), (year, gross)
            assert js["net"] == pytest.approx(py.net, abs=1e-6), (year, gross)
        else:
            assert js["net"] is None and js["usc"] is None and js["prsi"] is None


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_js_percentile_function(data, tmp_path):
    (tmp_path / "data.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    (tmp_path / "cases.json").write_text("[]", encoding="utf-8")
    out = subprocess.run([NODE, str(ROOT / "tests" / "parity_check.js"), str(ROOT / "src" / "irefin" / "static" / "engine.js"), str(tmp_path / "data.json"), str(tmp_path / "cases.json")],
                         capture_output=True, text=True, check=True).stdout
    p = json.loads(out)["percentiles"]
    # 30,000 lies between p25 (20,000) and p50 (33,000): 25 + 10/13 * 25
    assert p[0]["pct"] == pytest.approx(25 + 10 / 13 * 25)
    assert p[1]["pct"] is None and "below" in p[1]["text"]
    assert p[2]["pct"] is None and "top 5%" in p[2]["text"]
    assert p[3]["pct"] == pytest.approx(50.0)


def test_data_has_what_the_page_needs(data):
    assert set(data["rules"]) == set(te.load_rules().index)
    assert set(data["levies"]) == set(range(2001, 2011))
    assert data["effective_vat_pct"][2025] > 8 and 2011 in data["earnings_percentiles"]
    assert data["cofog"][2024]["Health"] > 20_000  # EUR million
    # JSON-safe: no NaN anywhere
    json.dumps(data, allow_nan=False)


def test_page_is_built_and_engine_copy_is_identical():
    paths = tool.build()
    html = paths[0].read_text(encoding="utf-8")
    assert "__DATA__" not in html and "const D = {" in html and '<script src="engine.js">' in html
    assert paths[1].read_text(encoding="utf-8") == (ROOT / "src" / "irefin" / "static" / "engine.js").read_text(encoding="utf-8")
    d = json.loads(re.search(r"const D = (\{.*?\});\nconst E", html, re.S).group(1))
    assert "rules" in d and "2025" in d["rules"]
    assert "q.total_direct/gross*0" not in html  # leftover from an earlier draft


def test_tool_nav_links_point_at_real_report_sections():
    html = tool.build()[0].read_text(encoding="utf-8")
    report = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    anchors = re.findall(r'href="index.html#([^"]+)"', html)
    assert len(anchors) == 11
    for a in anchors:
        assert f'<h2 id="{a}"' in report, a
