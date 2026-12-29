"""Write the dashboard as text, for AI agents, search engines and anyone who would rather
read the numbers: index.md, data-quality.md, llms.txt, two JSON files, robots.txt and a sitemap.

Runs after `observable build`, and reads the result files that build just put in dist/, so
the text and the charts are the same numbers. `npm run build` calls it.
"""

import json
import shutil
import sys
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = "https://quality.exagrow.com"
SOURCE_PAGE = "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page"
CREDIT = f"Source: NYC Taxi and Limousine Commission trip record data ({SOURCE_PAGE}). It is the city's public data. The summaries and rule results are by Exagrow, under the MIT License."
FILES = f"""## Files

- [Operations by month]({SITE}/index.md): trips, fares, driver pay, and waits for Uber and Lyft
- [Data quality rules]({SITE}/data-quality.md): every rule, what it tests, and its latest result
- [Operations as JSON]({SITE}/data/monthly.json)
- [Data quality results as JSON]({SITE}/data/quality.json)
- [The dashboard]({SITE}/), for people
- [The code](https://github.com/Exagrow/data-quality-dashboard)

{CREDIT}
"""


def built(name):
    """A data file the build published, whose name carries a content hash."""
    stem, ext = name.rsplit(".", 1)
    found = list((DIST / "_file" / "data").glob(f"{stem}.*.{ext}"))
    if len(found) != 1:
        raise SystemExit(f"write_text: expected one built {name}, found {len(found)}")
    return found[0]


def load(name):
    return json.loads(built(name).read_text())


def table(head, rows):
    def cell(value):
        return " ".join(str(value).split()).replace("|", "\\|")
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(cell(c) for c in line) + " |" for line in lines)


def month_name(month):
    return date.fromisoformat(f"{month}-01").strftime("%B %Y")


def monthly():
    """The Operations tab's measures (src/components/format.js), per month and company."""
    rows = duckdb.sql(f"""
        SELECT month, company, sum(trips)::BIGINT, sum(fares), sum(driver_pay),
               1 - sum(driver_pay) / sum(fares), sum(wait_seconds) / sum(wait_trips) / 60, sum(miles) / sum(trips)
        FROM read_parquet('{built("trips/daily.parquet")}') GROUP BY ALL ORDER BY month DESC, company DESC
    """).fetchall()
    return [{"month": m, "company": c, "trips": t, "gross_fares_usd": round(f), "driver_pay_usd": round(p),
             "platform_share_of_fares": round(s, 4), "average_wait_minutes": round(w, 2), "average_trip_miles": round(d, 2)}
            for m, c, t, f, p, s, w, d in rows]


def quality_results(month):
    """Each rule with its result for one month, both companies together."""
    registry, results = load("quality/rules.json"), load("quality/months.json")["results"]
    counts = dict((r, (f, c)) for r, f, c in duckdb.sql(f"""
        SELECT rule, sum(failed)::BIGINT, sum(checked)::BIGINT
        FROM read_parquet('{built("quality/quality.parquet")}') WHERE month = '{month}' GROUP BY rule
    """).fetchall())
    out = []
    for rule in registry["rules"]:
        entry = {k: rule[k] for k in ("id", "name", "dimension", "severity", "verdict", "grain", "test", "why", "note")}
        if rule["id"] in counts:
            failed, checked = counts[rule["id"]]
            entry["result"] = {"failed": failed, "checked": checked, "share": failed / checked if checked else None}
        else:
            entry["result"] = {"checks": [{k: r[k] for k in ("company", "status", "detail")}
                                          for r in results if r["rule"] == rule["id"] and r["month"] == month]}
        out.append(entry)
    return registry["dimensions"], out


def result_text(result):
    if "checks" in result:
        return " ".join(f"{c['company']}: {c['status']}. {c['detail']}" for c in result["checks"]) or "Not run"
    if not result["checked"]:
        return "Nothing to check"
    if not result["failed"]:
        return f"None of {result['checked']:,}"
    share = 100 * result["share"]
    return f"{result['failed']:,} of {result['checked']:,} ({'under 0.01' if share < 0.01 else f'{share:.2f}'}%)"


def main():
    if not DIST.is_dir():
        sys.exit("write_text: no dist/; run `npm run build`")
    ops = monthly()
    months = sorted({r["month"] for r in ops})
    latest = months[-1]
    dimensions, rules = quality_results(latest)
    span = f"{month_name(months[0])} to {month_name(latest)}"
    trips = sum(r["trips"] for r in ops)

    index = f"""# NYC Rideshare Data Quality

> A live dashboard of every Uber and Lyft trip reported to the NYC Taxi and Limousine Commission: {trips:,} trips, {span}, with {len(rules)} data quality rules run against all of them.

It updates itself on the third of each month; the city publishes each month about two months behind. It is a demonstration by Exagrow, built as the reference for the DAMA-MN workshop "Building a Live Data Quality Dashboard with Claude Code."

## Operations by month

Gross fares are the base passenger fare, before tolls, taxes, surcharges, and tips. The platform's share is what is left of that fare after driver pay. The wait is from request to pickup.

{table(["Month", "Company", "Trips", "Gross fares", "Driver pay", "Platform's share", "Average wait", "Average trip"],
       [[month_name(r["month"]), r["company"], f"{r['trips']:,}", f"${r['gross_fares_usd']:,}", f"${r['driver_pay_usd']:,}",
         f"{r['platform_share_of_fares']:.1%}", f"{r['average_wait_minutes']:.1f} min", f"{r['average_trip_miles']:.1f} mi"] for r in ops])}

{FILES}"""

    sections = []
    for name, question in dimensions.items():
        mine = [r for r in rules if r["dimension"] == name]
        sections.append(f"## {name.capitalize()}\n\n{question}\n\n" + table(
            ["Rule", "Name", "Tests", "Kind", f"Found in {month_name(latest)}", "Why it matters", "What we found"],
            [[r["id"], r["name"], r["test"], r["verdict"].capitalize(), result_text(r["result"]), r["why"], r["note"]] for r in mine]))
    quality = f"""# Data Quality Rules for NYC Rideshare Trips

> {len(rules)} rules in {len(dimensions)} dimensions, run against every Uber and Lyft trip in the city's files, not a sample. Results are for {month_name(latest)}, both companies together.

Each finding is one of three kinds. A defect means the record is wrong or something is missing. A business rule means the record is right and a rule written from the documentation alone would raise a false alarm. A documentation gap means nothing the city publishes lets a reader tell.

{chr(10).join(s + chr(10) for s in sections)}
{FILES}"""

    about = {"source": "NYC Taxi and Limousine Commission, High Volume For-Hire Vehicle trip records",
             "source_page": SOURCE_PAGE, "publisher": "Exagrow", "license": "MIT for the summaries; the trip data is the city's public data"}
    shutil.copytree(ROOT / "static", DIST, dirs_exist_ok=True)
    (DIST / "data").mkdir(exist_ok=True)
    (DIST / "data" / "monthly.json").write_text(json.dumps({**about, "months": ops}, indent=1))
    (DIST / "data" / "quality.json").write_text(json.dumps({**about, "month": latest, "dimensions": dimensions, "rules": rules}, indent=1))
    (DIST / "index.md").write_text(index)
    (DIST / "llms.txt").write_text(index)
    (DIST / "data-quality.md").write_text(quality)
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    urls = "\n".join(f"  <url><loc>{SITE}{p}</loc></url>" for p in ("/", "/data-quality", "/ui-reference"))
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n')
    # Netlify's own file for response headers.
    (DIST / "_headers").write_text("/*.md\n  Content-Type: text/markdown; charset=utf-8\n  Access-Control-Allow-Origin: *\n/data/*\n  Access-Control-Allow-Origin: *\n")
    print(f"write_text: {len(months)} months and {len(rules)} rules written to {DIST}")


if __name__ == "__main__":
    main()
