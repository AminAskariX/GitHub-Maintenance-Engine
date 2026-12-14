"""Collect public GitHub repository metadata and publish daily snapshots."""
import argparse
import html
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

OWNER = "AminAskariX"
EXCLUDE = {"github-maintenance-engine"}

def fetch_page(owner, page):
    url = "https://api.github.com/users/" + quote(owner, safe="") + "/repos?"
    url += urlencode({"type": "owner", "per_page": 100, "page": page, "sort": "full_name"})
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "portfolio-analytics",
               "X-GitHub-Api-Version": "2022-11-28"}
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        payload = json.load(response)
    if not isinstance(payload, list):
        raise ValueError("Expected repository list")
    return payload

def collect(owner, fetch=fetch_page):
    repositories = {}
    for page in range(1, 101):
        batch = fetch(owner, page)
        for row in batch:
            if row.get("private") is not False or row.get("visibility") != "public":
                continue
            if row["owner"]["login"].casefold() != owner.casefold():
                continue
            if row["name"].casefold() in EXCLUDE:
                continue
            item = {"name": row["name"], "stars": int(row["stargazers_count"]),
                    "forks": int(row["forks_count"]),
                    "open_issues_and_prs": int(row["open_issues_count"]),
                    "language": row.get("language"), "fork": bool(row["fork"]),
                    "archived": bool(row["archived"]), "pushed_at": row.get("pushed_at")}
            repositories[row["id"]] = item
        if len(batch) < 100:
            return sorted(repositories.values(), key=lambda item: item["name"].casefold())
    raise RuntimeError("Pagination limit reached; refusing to publish an incomplete snapshot")

def totals(rows):
    return {"repositories": len(rows), "originals": sum(not r["fork"] for r in rows),
            "forked_repositories": sum(r["fork"] for r in rows),
            "archived": sum(r["archived"] for r in rows),
            "stars": sum(r["stars"] for r in rows), "forks": sum(r["forks"] for r in rows),
            "open_issues_and_prs": sum(r["open_issues_and_prs"] for r in rows)}

ROW_FIELDS = {"name", "stars", "forks", "open_issues_and_prs", "language", "fork", "archived", "pushed_at"}
SNAPSHOT_FIELDS = {"schema_version", "date_utc", "owner", "totals", "repositories"}

def validate_snapshot(snapshot):
    if set(snapshot) != SNAPSHOT_FIELDS or snapshot["owner"] != OWNER or snapshot["schema_version"] != 1:
        raise ValueError("Unexpected snapshot schema")
    day = snapshot["date_utc"]
    if not isinstance(day, str) or datetime.strptime(day, "%Y-%m-%d").strftime("%Y-%m-%d") != day:
        raise ValueError("Invalid snapshot date")
    rows = snapshot["repositories"]
    if not isinstance(rows, list):
        raise ValueError("Invalid repository list")
    names = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != ROW_FIELDS:
            raise ValueError("Unexpected repository fields")
        name = row["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name) or name in {".", ".."}:
            raise ValueError("Invalid repository name")
        if name.casefold() in names or name.casefold() in EXCLUDE:
            raise ValueError("Duplicate or excluded repository")
        names.add(name.casefold())
        for key in ("stars", "forks", "open_issues_and_prs"):
            if type(row[key]) is not int or row[key] < 0:
                raise ValueError("Invalid repository count")
        for key in ("fork", "archived"):
            if type(row[key]) is not bool:
                raise ValueError("Invalid repository flag")
        language = row["language"]
        if language is not None and (not isinstance(language, str) or not re.fullmatch(r"[A-Za-z0-9 .+#_()/-]{1,64}", language)):
            raise ValueError("Unexpected language value")
        stamp = row["pushed_at"]
        if stamp is not None and (not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", stamp)):
            raise ValueError("Invalid public push timestamp")
    if snapshot["totals"] != totals(rows):
        raise ValueError("Snapshot totals do not match")
    return snapshot

def make_snapshot(rows, day):
    return validate_snapshot({"schema_version": 1, "date_utc": day, "owner": OWNER,
            "totals": totals(rows), "repositories": rows})

def render(snapshot, history):
    esc = lambda x: html.escape(str(x), quote=True)
    stats = snapshot["totals"]
    previous = history[-2]["totals"] if len(history) > 1 else None
    cards = []
    for key, label in [("repositories", "Repositories"), ("originals", "Originals"),
                       ("stars", "Stars"), ("forks", "Forks"), ("open_issues_and_prs", "Open issues + PRs")]:
        delta = "" if previous is None else f" · {stats[key]-previous[key]:+d} vs previous"
        cards.append(f"<article><small>{label}</small><strong>{stats[key]}</strong><small>{esc(delta)}</small></article>")
    languages = Counter(r["language"] or "Unspecified" for r in snapshot["repositories"])
    language_html = "".join(f"<li>{esc(k)}: {v}</li>" for k, v in languages.most_common())
    rows = []
    for r in sorted(snapshot["repositories"], key=lambda x: (-x["stars"], x["name"].casefold())):
        url = "https://github.com/" + quote(snapshot["owner"], safe="") + "/" + quote(r["name"], safe="")
        kind = "Fork" if r["fork"] else "Original"
        if r["archived"]:
            kind += " · Archived"
        values = [kind, r["language"] or "—", r["stars"], r["forks"], r["open_issues_and_prs"],
                  (r["pushed_at"] or "—")[:10]]
        rows.append(f'<tr><td><a href="{esc(url)}">{esc(r["name"])}</a></td>' +
                    "".join(f"<td>{esc(v)}</td>" for v in values) + "</tr>")
    trend = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in
                    [s["date_utc"], s["totals"]["repositories"], s["totals"]["stars"],
                     s["totals"]["forks"], s["totals"]["open_issues_and_prs"]]) + "</tr>"
                    for s in reversed(history[-30:]))
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>Portfolio analytics</title><style>
:root{color-scheme:light dark;font:16px/1.6 system-ui;--accent:#288f8b}
body{max-width:1120px;margin:auto;padding:24px}h1{font-size:clamp(1.7rem,5vw,3rem);line-height:1.15}
small{opacity:.8}a{color:inherit;text-decoration-color:var(--accent)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
article{border:1px solid #8886;border-radius:12px;padding:16px}
strong{display:block;font-size:2rem;color:var(--accent)}.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:10px;border-bottom:1px solid #8885;white-space:nowrap}
footer{margin-top:32px;font-size:.85rem;opacity:.8}ul{display:flex;flex-wrap:wrap;gap:8px 24px;padding-left:20px}
</style><main><h1>GitHub Portfolio Analytics</h1>""" + f"""
<p>Public repository snapshot · {esc(snapshot["owner"])} · {esc(snapshot["date_utc"])} UTC</p>
<section class="cards">{"".join(cards)}</section>
<h2>Primary languages</h2><ul>{language_html}</ul>
<h2>Repositories</h2><div class="scroll"><table><thead><tr><th>Repository</th><th>Type</th><th>Language</th><th>Stars</th><th>Forks</th><th>Open issues + PRs</th><th>Last push UTC</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<h2>Last 30 snapshots</h2><div class="scroll"><table><thead><tr><th>Date UTC</th><th>Repositories</th><th>Stars</th><th>Forks</th><th>Open issues + PRs</th></tr></thead><tbody>{trend}</tbody></table></div>
<p><a href="latest.json">Download latest JSON</a></p>
<footer>Public metadata only. Forks are included and labeled. GitHub combines open issues and pull requests in its repository count; these are not separate counts. The collector repository is excluded to avoid self-measurement. Automated snapshots, not a measure of personal contributions.</footer></main></html>
"""

def run(root, day, fetch=fetch_page):
    parsed = datetime.strptime(day, "%Y-%m-%d")
    if parsed.strftime("%Y-%m-%d") != day:
        raise ValueError("Invalid snapshot date")
    target = root / "reports" / day[:4] / day[5:7] / (day[8:10] + ".json")
    # Reject unexpected historical fields before publishing any dashboard.
    history = [validate_snapshot(json.loads(p.read_text(encoding="utf-8"))) for p in
               sorted((root / "reports").glob("*/*/*.json"))]
    if target.exists():
        print("Snapshot already exists for " + day)
        return False
    snapshot = make_snapshot(collect(OWNER, fetch), day)
    history.append(snapshot)
    history.sort(key=lambda s: s["date_utc"])
    latest = history[-1]
    dashboard = render(latest, history)
    payload = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "index.html").write_text(dashboard, encoding="utf-8")
    (root / "docs" / "latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    target.write_text(payload, encoding="utf-8")
    print(f"Recorded {len(snapshot['repositories'])} public repositories for {day}")
    return True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    run(args.root, datetime.now(timezone.utc).date().isoformat())

if __name__ == "__main__":
    main()
