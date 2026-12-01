import json
import re
from pathlib import Path

import build_report

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "powerbi" / "SaudiRealEstate.SemanticModel" / "definition" / "tables"
PAGES = ROOT / "powerbi" / "SaudiRealEstate.Report" / "definition" / "pages"


def model_fields() -> set[tuple[str, str]]:
    fields = set()
    for tmdl in MODEL.glob("*.tmdl"):
        txt = tmdl.read_text(encoding="utf-8-sig")
        table = re.search(r"^table\s+'?([^'\n]+?)'?\s*$", txt, re.M).group(1)
        for quoted, bare in re.findall(r"^\t(?:measure|column)\s+(?:'([^']+)'|([^\s=']+))", txt, re.M):
            fields.add((table, quoted or bare))
    return fields


def walk_fields(obj):
    if isinstance(obj, dict):
        for kind in ("Measure", "Column"):
            if kind in obj and "SourceRef" in obj[kind].get("Expression", {}) and "Entity" in obj[kind]["Expression"]["SourceRef"]:
                yield obj[kind]["Expression"]["SourceRef"]["Entity"], obj[kind]["Property"]
        for v in obj.values():
            yield from walk_fields(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_fields(v)


def test_build_writes_six_pages():
    pages = build_report.build()
    assert [p.display for p in pages] == ["Executive Overview", "Regions & Cities", "District Explorer",
                                          "Market Segments", "Financing & Macro", "Data Quality & Method"]
    order = json.loads((PAGES / "pages.json").read_text(encoding="utf-8"))["pageOrder"]
    assert order == [p.name for p in pages]
    assert sorted(d.name for d in PAGES.iterdir() if d.is_dir()) == sorted(order)


def test_every_field_exists_in_model():
    known = model_fields()
    assert ("_Measures", "Deals") in known and ("dim_date", "year") in known
    missing = set()
    for vf in PAGES.glob("*/visuals/*/visual.json"):
        for f in walk_fields(json.loads(vf.read_text(encoding="utf-8"))):
            if f not in known:
                missing.add((vf.parent.name, *f))
    assert not missing, missing


def test_visuals_fit_on_page_and_names_unique():
    names = []
    for vf in PAGES.glob("*/visuals/*/visual.json"):
        v = json.loads(vf.read_text(encoding="utf-8"))
        pos = v["position"]
        assert pos["x"] >= 0 and pos["y"] >= 0, vf
        assert pos["x"] + pos["width"] <= 1920 and pos["y"] + pos["height"] <= 1080, (vf, pos)
        names.append(v["name"])
        assert vf.parent.name == v["name"]
    assert len(names) == len(set(names))


def test_theme_registered():
    report = json.loads((ROOT / "powerbi/SaudiRealEstate.Report/definition/report.json").read_text(encoding="utf-8"))
    assert report["themeCollection"]["customTheme"]["name"] == build_report.THEME_NAME
    assert (ROOT / "powerbi/SaudiRealEstate.Report/StaticResources/RegisteredResources" / build_report.THEME_NAME).exists()
