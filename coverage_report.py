from collect import *
from collections import Counter

rows = [v[-1] for v in read(root / "history.json", {}).values()]
health = read(root / "health.json", {})


def period(group):
    dates = sorted(x["date"] for x in group if x["date"])
    return (dates[0], dates[-1]) if dates else ("Undated", "Undated")


lines = [
    "# Collection report",
    "",
    f"Snapshot from {max(h['attempt'] for h in health.values())} UTC. {len(rows)} distinct records. Dates refer to the event, publication, first bill action, presentment or source cover date. A future date is a listing. See [scope and limitations](COVERAGE.md).",
    "",
    "|Jurisdiction|Type|Count|First|Last|",
    "|---|---|---:|---|---|",
]
for place in places:
    group = [r for r in rows if r["place"] == place]
    for kind in ["All"] + sorted(set(r["kind"] for r in group)):
        part = [r for r in group if kind == "All" or r["kind"] == kind]
        a, b = period(part)
        lines.append(f"|{place}|{kind}|{len(part)}|{a}|{b}|")
lines.extend(["", "## Feeds with gaps", ""])
for h in health.values():
    if h["status"] != "Collected":
        lines.append(
            f"- [{h['place']} · {h['label']}]({h['url']}) · {h['status']} · checked {h['attempt']} · last success {h.get('success') or 'unavailable'}"
        )
Path("REPORT.md").write_text("\n".join(lines) + "\n", "utf8")
