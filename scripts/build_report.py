"""Generate the Power BI report pages (PBIR format) and theme as code.

Writes powerbi/SaudiRealEstate.Report/definition/pages/** and the custom
theme, replacing whatever pages exist. Close Power BI Desktop WITHOUT saving
before running, then reopen powerbi/SaudiRealEstate.pbip.

Usage:  python scripts/build_report.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "powerbi" / "SaudiRealEstate.Report"
DEF = REPORT / "definition"
THEME_NAME = "SaudiRealEstateTheme.json"

VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.13.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"

GREEN, GOLD, SAND, INK, GREY, LINE, BG = "#0B6E4F", "#C9A227", "#D9C7A1", "#1F2933", "#52606D", "#E4E7EB", "#F4F1EA"
W, H, M, G = 1920, 1080, 24, 16

# --------------------------------------------------------------------------- helpers


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def text(s: str) -> dict:
    return lit("'" + s.replace("'", "''") + "'")


def num(n: float) -> dict:
    return lit(f"{n}D")


TRUE, FALSE = lit("true"), lit("false")


def colour(c: str) -> dict:
    return {"solid": {"color": text(c)}}


def measure(name: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def column(entity: str, name: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": name}}


def proj(field: dict, display: str | None = None) -> dict:
    kind = next(iter(field))
    entity = field[kind]["Expression"]["SourceRef"]["Entity"]
    prop = field[kind]["Property"]
    p = {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def roles(**role_fields) -> dict:
    return {role: {"projections": [f if "field" in f else proj(f) for f in fields]}
            for role, fields in role_fields.items()}


class Page:
    def __init__(self, name: str, display: str):
        self.name, self.display, self.visuals = name, display, []

    def add(self, vtype: str, x, y, w, h, *, query=None, sort=None, title=None,
            objects=None, container=None, sync=None, subtitle=None):
        idx = len(self.visuals)
        vc = {"title": [{"properties": {"show": TRUE if title else FALSE,
                                        **({"text": text(title)} if title else {})}}]}
        if subtitle:
            vc["subTitle"] = [{"properties": {"show": TRUE, "text": text(subtitle)}}]
        vc.update(container or {})
        visual = {"visualType": vtype, "objects": objects or {}, "visualContainerObjects": vc,
                  "drillFilterOtherVisuals": True}
        if query:
            visual["query"] = {"queryState": query}
            if sort:
                visual["query"]["sortDefinition"] = {"sort": sort, "isDefaultSort": False}
        if sync:
            visual["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        self.visuals.append({
            "$schema": VC_SCHEMA,
            "name": f"{self.name}_{idx:02d}_{vtype}"[:50],
            "position": {"x": x, "y": y, "z": idx * 1000, "width": w, "height": h, "tabOrder": idx * 1000},
            "visual": visual,
        })
        return self


def textbox(page: Page, x, y, w, h, paragraphs: list[list[tuple[str, dict]]]):
    paras = [{"textRuns": [{"value": v, "textStyle": style} for v, style in runs]} for runs in paragraphs]
    page.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paras}}]},
             container={"background": [{"properties": {"show": FALSE}}],
                        "border": [{"properties": {"show": FALSE}}]})


H1 = {"fontWeight": "bold", "fontSize": "24pt", "color": INK}
SUB = {"fontSize": "11pt", "color": GREY}
BODY = {"fontSize": "11pt", "color": INK}
BOLD = {"fontSize": "11pt", "color": GREEN, "fontWeight": "bold"}
SMALL = {"fontSize": "9pt", "color": GREY}


def header(page: Page, title: str, subtitle: str, slicers: bool = True):
    textbox(page, M, 12, 1280, 84, [[(title, H1)], [(subtitle, SUB)]])
    if not slicers:
        return
    x = W - M - 3 * 200 - 2 * 12
    for field, label, group in [(column("dim_date", "year"), "Year", "year"),
                                (column("dim_region", "region_en"), "Region", "region"),
                                (column("dim_classification", "classification_en"), "Property class", "class")]:
        page.add("slicer", x, 16, 200, 76, query=roles(Values=[proj(field, label)]), sync=group,
                 objects={"data": [{"properties": {"mode": text("Dropdown")}}],
                          "header": [{"properties": {"show": TRUE, "fontColor": colour(GREY)}}]})
        x += 212


def card(page: Page, x, y, w, h, m: str, label: str, colour_hex: str = GREEN):
    page.add("card", x, y, w, h, query=roles(Values=[proj(measure(m), label)]),
             objects={"labels": [{"properties": {"color": colour(colour_hex), "fontSize": num(30),
                                                 "labelDisplayUnits": num(1)}}],
                      "categoryLabels": [{"properties": {"show": TRUE, "color": colour(GREY), "fontSize": num(11)}}]})


def kpi_row(page: Page, y: int, items: list[tuple[str, str]]):
    n = len(items)
    w = (W - 2 * M - (n - 1) * G) // n
    for i, (m, label) in enumerate(items):
        card(page, M + i * (w + G), y, w, 120, m, label)


CAT_AXIS = {"categoryAxis": [{"properties": {"axisType": text("Categorical"), "showAxisTitle": FALSE}}],
            "valueAxis": [{"properties": {"showAxisTitle": FALSE}}]}
QUARTER_SORT = [{"field": column("dim_date", "quarter_label"), "direction": "Ascending"}]
YEAR_SORT = [{"field": column("dim_date", "year"), "direction": "Ascending"}]

# --------------------------------------------------------------------------- pages


def overview() -> Page:
    p = Page("overview", "Executive Overview")
    header(p, "Saudi Real Estate Market, 2020 – Q1 2026",
           "1.4M Ministry of Justice sale transactions, cleaned with SQL (DuckDB) and modelled in Power BI")
    kpi_row(p, 108, [("Total Value (SAR bn)", "Sales value (SAR bn)"),
                     ("Deals", "Transactions"),
                     ("Median Price per m²", "Median price per m² (SAR)"),
                     ("Value YoY %", "Value vs prior year*"),
                     ("Median Price per m² YoY %", "Price per m² vs prior year*")])
    top = 108 + 120 + G
    p.add("lineClusteredColumnComboChart", M, top, 1180, 400,
          query=roles(Category=[column("dim_date", "quarter_label")],
                      Y=[proj(measure("Total Value (SAR bn)"), "Value (SAR bn)")],
                      Y2=[proj(measure("Deals"), "Deals")]),
          sort=QUARTER_SORT, title="Sales value by quarter (bars) and number of deals (line)",
          subtitle="2025 Q2 was not published by the Ministry of Justice", objects=CAT_AXIS)
    p.add("clusteredBarChart", M + 1180 + G, top, W - 2 * M - 1180 - G, 400,
          query=roles(Category=[column("dim_region", "region_en")],
                      Y=[proj(measure("Share of National Value"), "Share of value")]),
          sort=[{"field": measure("Share of National Value"), "direction": "Descending"}],
          title="Riyadh and Makkah regions hold most of the value", objects=CAT_AXIS)
    low = top + 400 + G
    p.add("tableEx", M, low, 1180, H - low - M,
          query=roles(Values=[proj(column("dim_location", "city_en"), "City"),
                              proj(measure("Total Value (SAR bn)"), "Value (SAR bn)"),
                              proj(measure("Share of National Value"), "Share"),
                              proj(measure("Deals"), "Deals"),
                              proj(measure("Median Price per m²"), "Median SAR/m²"),
                              proj(measure("Value YoY %"), "Value YoY*")]),
          sort=[{"field": measure("Total Value (SAR bn)"), "direction": "Descending"}],
          title="Cities ranked by sales value")
    textbox(p, M + 1180 + G, low, W - 2 * M - 1180 - G, H - low - M, [
        [("Key insights", {**H1, "fontSize": "14pt"})],
        [("Riyadh city alone is 44% of all sales value", BOLD), (" and Riyadh + Jeddah are 61%. The market is highly concentrated in two cities.", BODY)],
        [("2024 was the peak year: ", BOLD), ("value rose 39% vs 2023 on comparable quarters.", BODY)],
        [("2025 cooled in activity: ", BOLD), ("value −23% and deals −21% vs 2024 (Q1, Q3, Q4 compared), while the official price index still rose 2.3%.", BODY)],
        [("The raw median price per m² is not a price index: ", BOLD), ("it rose 2.2× in 2021–25 while the official index rose 24%, most likely because of a shift in where and what is sold.", BODY)],
        [("* YoY compares only quarters published in both years and shows 2025 unless one year is selected.", SMALL)],
    ])
    return p


def regions() -> Page:
    p = Page("regions", "Regions & Cities")
    header(p, "Regions & Cities", "Where prices are highest, and which smaller cities are rising fastest")
    top = 108
    p.add("pivotTable", M, top, 1100, 460,
          query=roles(Rows=[proj(column("dim_region", "region_en"), "Region")],
                      Columns=[proj(column("dim_date", "year"), "Year")],
                      Values=[proj(measure("Median Price per m²"), "Median SAR/m²")]),
          title="Median price per m² by region and year (SAR, outliers excluded)")
    p.add("clusteredBarChart", M + 1100 + G, top, W - 2 * M - 1100 - G, 460,
          query=roles(Category=[column("dim_region", "region_en")],
                      Y=[proj(measure("Median Price per m² YoY %"), "Price per m² YoY*")]),
          sort=[{"field": measure("Median Price per m² YoY %"), "direction": "Descending"}],
          title="Price per m² change vs prior year by region*", objects=CAT_AXIS)
    low = top + 460 + G
    p.add("scatterChart", M, low, 1100, H - low - M,
          query=roles(Category=[proj(column("dim_location", "city_en"), "City")],
                      X=[proj(measure("Median Price per m²"), "Median SAR/m² (selected period)")],
                      Y=[proj(measure("Emerging City Score"), "Residential price growth per year 2021–25")],
                      Size=[proj(measure("Deals"), "Deals")]),
          title="Emerging cities: lower-priced cities with the fastest residential price growth",
          subtitle="Cities with ≥500 clean residential deals in 2021 and 2025 and a 2021 price below the national median")
    p.add("tableEx", M + 1100 + G, low, W - 2 * M - 1100 - G, H - low - M,
          query=roles(Values=[proj(column("dim_location", "city_en"), "City"),
                              proj(column("dim_location", "region_en"), "Region"),
                              proj(measure("Emerging City Score"), "Growth / yr"),
                              proj(measure("Clean Deals"), "Clean deals")]),
          sort=[{"field": measure("Emerging City Score"), "direction": "Descending"}],
          title="Emerging city ranking")
    return p


def districts() -> Page:
    p = Page("districts", "District Explorer")
    header(p, "District Explorer", "Pick a city to compare its districts (district names as published, in Arabic)", slicers=False)
    city_filter = {"filter": {"Version": 2,
                              "From": [{"Name": "l", "Entity": "dim_location", "Type": 0}],
                              "Where": [{"Condition": {"In": {
                                  "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "l"}}, "Property": "city_en"}}],
                                  "Values": [[{"Literal": {"Value": "'Riyadh'"}}]]}}}]}}
    x = W - M - 3 * 200 - 2 * 12
    p.add("slicer", x, 16, 200, 76, query=roles(Values=[proj(column("dim_location", "city_en"), "City")]),
          objects={"data": [{"properties": {"mode": text("Dropdown")}}],
                   "selection": [{"properties": {"singleSelect": TRUE}}],
                   "general": [{"properties": {"filter": city_filter}}]})
    p.add("slicer", x + 212, 16, 200, 76, query=roles(Values=[proj(column("dim_date", "year"), "Year")]),
          sync="year", objects={"data": [{"properties": {"mode": text("Dropdown")}}]})
    p.add("slicer", x + 424, 16, 200, 76,
          query=roles(Values=[proj(column("dim_classification", "classification_en"), "Property class")]),
          sync="class", objects={"data": [{"properties": {"mode": text("Dropdown")}}]})
    kpi_row(p, 108, [("Deals", "Transactions"), ("Total Value (SAR bn)", "Sales value (SAR bn)"),
                     ("Median Price per m²", "Median price per m² (SAR)"),
                     ("Median Deal Price (SAR)", "Median deal price (SAR)")])
    top = 108 + 120 + G
    p.add("clusteredBarChart", M, top, 900, H - top - M,
          query=roles(Category=[proj(column("dim_location", "district_ar"), "District")],
                      Y=[proj(measure("Deals"), "Deals")]),
          sort=[{"field": measure("Deals"), "direction": "Descending"}],
          title="Most active districts (number of deals)", objects=CAT_AXIS)
    p.add("tableEx", M + 900 + G, top, W - 2 * M - 900 - G, H - top - M,
          query=roles(Values=[proj(column("dim_location", "district_ar"), "District"),
                              proj(measure("Deals"), "Deals"),
                              proj(measure("Median Price per m² (30+ deals)"), "Median SAR/m²"),
                              proj(measure("Median Price per m² YoY % (30+ deals)"), "SAR/m² YoY*"),
                              proj(measure("Total Value (SAR bn)"), "Value (SAR bn)")]),
          sort=[{"field": measure("Median Price per m² (30+ deals)"), "direction": "Descending"}],
          title="Districts by median price per m² (districts with 30+ clean deals)")
    return p


def segments() -> Page:
    p = Page("segments", "Market Segments")
    header(p, "Market Segments", "Residential vs commercial vs agricultural, and how deal sizes are shifting")
    top = 108
    p.add("donutChart", M, top, 560, 450,
          query=roles(Category=[proj(column("dim_classification", "classification_en"), "Class")],
                      Y=[proj(measure("Total Value (SAR bn)"), "Value (SAR bn)")]),
          title="Share of sales value by property class")
    p.add("lineChart", M + 560 + G, top, W - 2 * M - 560 - G, 450,
          query=roles(Category=[column("dim_date", "year")],
                      Y=[proj(measure("Median Price per m²"), "Median SAR/m²")],
                      Series=[proj(column("dim_classification", "classification_en"), "Class")]),
          sort=YEAR_SORT, title="Median price per m² by property class", objects=CAT_AXIS)
    low = top + 450 + G
    p.add("hundredPercentStackedColumnChart", M, low, W - 2 * M, H - low - M,
          query=roles(Category=[column("dim_date", "year")],
                      Series=[proj(column("fact_sales", "deal_size_band"), "Deal size (SAR)")],
                      Y=[proj(measure("Deals"), "Deals")]),
          sort=YEAR_SORT, title="Deals are getting bigger: deals of SAR 1M+ rose from 12% (2020) to 21% (2025)", objects=CAT_AXIS)
    return p


def financing() -> Page:
    p = Page("financing", "Financing & Macro")
    header(p, "Financing & Macro Context",
           "SAMA mortgage lending, GASTAT price index (via KAPSARC) and REGA rents next to MOJ sales", slicers=False)
    kpi_row(p, 108, [("Bank RE Loans Outstanding (SAR bn)", "Bank real-estate loans outstanding, latest (SAR bn)"),
                     ("New Mortgage Finance (SAR bn)", "New residential mortgages, all years (SAR bn)"),
                     ("Price Index (2023=100)", "Price index, average of selected quarters (2023=100)")])
    top = 108 + 120 + G
    half = (W - 2 * M - G) // 2
    p.add("lineClusteredColumnComboChart", M, top, half, 400,
          query=roles(Category=[column("dim_date", "year")],
                      Y=[proj(measure("New Mortgage Finance (SAR bn)"), "New mortgages (SAR bn)")],
                      Y2=[proj(measure("Deals"), "MOJ deals")]),
          sort=YEAR_SORT, title="New residential mortgages halved after 2021 (bars) while MOJ deals held up better (line)",
          objects=CAT_AXIS)
    p.add("lineChart", M + half + G, top, half, 400,
          query=roles(Category=[column("dim_date", "quarter_label")],
                      Y=[proj(measure("Price Index (2023=100)"), "Price index (2023=100)")]),
          sort=QUARTER_SORT, title="Official real estate price index (2023 = 100)", objects=CAT_AXIS)
    low = top + 400 + G
    p.add("clusteredColumnChart", M, low, half, H - low - M,
          query=roles(Category=[column("dim_date", "year")],
                      Y=[proj(measure("Bank RE Loans Outstanding (SAR bn)"), "Loans outstanding (SAR bn)")]),
          sort=YEAR_SORT, title="Bank real-estate loans outstanding, end of year (SAR bn)", objects=CAT_AXIS)
    p.add("lineChart", M + half + G, low, half, H - low - M,
          query=roles(Category=[column("dim_date", "year")],
                      Y=[proj(measure("Avg Residential Rent (SAR)"), "Avg residential rent (SAR / yr)")]),
          sort=YEAR_SORT, title="Average residential rent as published by REGA (SAR per year)", objects=CAT_AXIS)
    return p


def quality() -> Page:
    p = Page("quality", "Data Quality & Method")
    header(p, "Data Quality & Method", "What was cleaned, what was excluded, and why", slicers=False)
    top = 108
    kpi_row(p, top, [("Deals", "Clean transactions"), ("Clean Deals", "Used for price measures"),
                     ("Outlier Rate", "Flagged as outliers")])
    top += 120 + G
    p.add("columnChart", M, top, 1180, 420,
          query=roles(Category=[column("dim_date", "quarter_label")],
                      Series=[proj(column("fact_sales", "outlier_reason"), "Outlier reason")],
                      Y=[proj(measure("Deals"), "Deals")]),
          sort=QUARTER_SORT, title="Deals per quarter, by outlier flag (blank = clean)",
          subtitle="2025 Q2 is missing: the file published as 2025 Q2 repeats the 2024 Q2 deals", objects=CAT_AXIS)
    p.add("tableEx", M + 1180 + G, top, W - 2 * M - 1180 - G, 420,
          query=roles(Values=[proj(column("quality_summary", "check_name"), "Check"),
                              proj(column("quality_summary", "value"), "Value")]),
          title="Pipeline quality summary (from sql/03_quality_checks.sql)")
    low = top + 420 + G
    textbox(p, M, low, W - 2 * M, H - low - M, [
        [("Method", {**H1, "fontSize": "14pt"})],
        [("Pipeline: ", BOLD), ("25 raw MOJ CSV files → DuckDB SQL (types, two date formats, 33 region spellings → 13 regions, Arabic spelling variants merged, de-duplication) → Parquet → Power BI. An independent pandas recount matches the SQL output within 0.06% for every year × region.", BODY)],
        [("Outliers (flagged, not deleted): ", BOLD), ("multi-parcel deals that repeat the full price on each parcel (≥ SAR 10M; ~148 bn SAR of double-counted value removed), areas ≤ 10 m², and price per m² outside 1.5 × IQR per city, class and year. Price measures exclude outliers; counts and value include every real deal.", BODY)],
        [("Caveats: ", BOLD), ("2025 Q2 not published; 2023 volumes fall ~35% vs 2021 (market slowdown or collection change); 2026 Q1 may be incomplete and is excluded from YoY; price per m² mixes land and buildings, so use the official index for price trends.", BODY)],
        [("Sources: Ministry of Justice, REGA, KAPSARC (GASTAT index), SAMA — Saudi National Open Data Portal, KSA Open Data License; mirrored by github.com/civillizard/Saudi-Real-Estate-Data.", SMALL)],
    ])
    return p


THEME = {
    "name": "Saudi Real Estate",
    "dataColors": [GREEN, GOLD, "#3E8E7E", SAND, INK, "#8C6D1F", "#7FB7A4", GREY, "#B5651D", "#A3B18A"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": GREEN,
    "good": GREEN, "neutral": GOLD, "bad": "#B42318",
    "textClasses": {
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 28, "color": GREEN},
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "header": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": GREY},
    },
    "visualStyles": {
        "*": {"*": {
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 10}],
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "padding": [{"top": 10, "bottom": 10, "left": 14, "right": 14}],
            "title": [{"fontColor": {"solid": {"color": INK}}, "fontSize": 12, "bold": True}],
            "subTitle": [{"fontColor": {"solid": {"color": GREY}}, "fontSize": 9}],
        }},
        "page": {"*": {"background": [{"color": {"solid": {"color": BG}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": BG}}, "transparency": 0}]}},
        "tableEx": {"*": {"columnHeaders": [{"backColor": {"solid": {"color": GREEN}},
                                             "fontColor": {"solid": {"color": "#FFFFFF"}}, "bold": True}]}},
        "pivotTable": {"*": {"columnHeaders": [{"backColor": {"solid": {"color": GREEN}},
                                                "fontColor": {"solid": {"color": "#FFFFFF"}}, "bold": True}]}},
    },
}


def write_theme_and_register() -> None:
    res = REPORT / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True, exist_ok=True)
    (res / THEME_NAME).write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    report_path = DEF / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    base = report["themeCollection"]["baseTheme"]
    report["themeCollection"]["customTheme"] = {
        "name": THEME_NAME, "reportVersionAtImport": base["reportVersionAtImport"], "type": "RegisteredResources"}
    packages = [p for p in report["resourcePackages"] if p["name"] != "RegisteredResources"]
    packages.append({"name": "RegisteredResources", "type": "RegisteredResources",
                     "items": [{"name": THEME_NAME, "path": THEME_NAME, "type": "CustomTheme"}]})
    report["resourcePackages"] = packages
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def write_pages(pages: list[Page]) -> None:
    pages_dir = DEF / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True)
    for page in pages:
        folder = pages_dir / page.name
        (folder / "visuals").mkdir(parents=True)
        (folder / "page.json").write_text(json.dumps({
            "$schema": PAGE_SCHEMA, "name": page.name, "displayName": page.display,
            "displayOption": "FitToPage", "height": H, "width": W}, indent=2), encoding="utf-8")
        for v in page.visuals:
            vdir = folder / "visuals" / v["name"]
            vdir.mkdir()
            (vdir / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": pages[0].name},
        indent=2), encoding="utf-8")


def build() -> list[Page]:
    pages = [overview(), regions(), districts(), segments(), financing(), quality()]
    write_theme_and_register()
    write_pages(pages)
    return pages


if __name__ == "__main__":
    for pg in build():
        print(f"{pg.display:<24} {len(pg.visuals)} visuals")
