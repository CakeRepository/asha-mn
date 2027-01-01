"""Collect public records. No page content is executed."""

import argparse, csv, hashlib, io, json, re, sqlite3, time
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
from urllib.parse import urljoin, urlparse
from collections import defaultdict
import requests, pymupdf
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

MN, B, S, H, M = "Minnesota", "Burnsville", "Savage", "Shakopee", "Minneapolis"
places = [MN, B, S, H, M]
lims = "https://lims.minneapolismn.gov"
revisor = "https://www.revisor.mn.gov"
budget = (
    lims
    + "/Download/FileV2/52795/2026%20Adopted%20Budget%20-%20reduced%20file%20size.pdf"
)
root = Path("data")
out = Path("public/data")
today = datetime.now(ZoneInfo("America/Chicago")).date()
now = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
sha = lambda b: hashlib.sha256(b).hexdigest()


def digest(v):
    return sha(json.dumps(v, sort_keys=True, ensure_ascii=False).encode())


def clean(a):
    return " ".join(a.get_text(" ", strip=True).split())


def day(s, fmt="%B %d, %Y"):
    return datetime.strptime(" ".join(s.split()), fmt).date().isoformat()


def soup(raw):
    return BeautifulSoup(raw.decode("utf8", "replace"), "html.parser")


def cents(s):
    return int(Decimal(s.replace(",", "").strip("$")) * 100)


def read(p, default):
    return json.loads(p.read_text("utf8")) if p.exists() else default


def save(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n", "utf8"
    )
    tmp.replace(p)


def safe(t):
    return not re.search(
        r"@|\b\d{3}[-. ]\d{3}[-. ]\d{4}|\b\d{1,6} [\w.-]+ (?:St|Street|Ave|Avenue|Road|Rd|Blvd|Place|Lane|Way|Drive)\b|\b(private|claimant|settlement|parcel|license application|lawsuit|PID|appellant|plaintiff|residence|v\.|reappointment|appointment|condemnation)\b",
        t,
        re.I,
    )


session = requests.Session()
session.headers["User-Agent"] = "Asha-MN/1 (+https://github.com/CakeRepository/asha-mn)"
session.mount(
    "https://",
    HTTPAdapter(
        max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504]
        )
    ),
)
last = {}


def fetch(u, headers=None):
    host = urlparse(u).hostname
    if not u.startswith("https://") or host not in hosts:
        raise ValueError("Unapproved URL")
    time.sleep(max(0, 1.1 - time.monotonic() + last.get(host, 0)))
    last[host] = time.monotonic()
    r = session.get(u, headers=headers or {}, timeout=(10, 50))
    r.raise_for_status()
    if urlparse(r.url).hostname != host and not (
        host == "shakopeemn.granicus.com"
        and r.url.startswith("https://docs.google.com/gview?url=")
    ):
        raise ValueError("Unexpected redirect")
    return r


denied = set()
hosts = {
    "content.govdelivery.com",
    "www.savagemn.gov",
    "www.burnsvillemn.gov",
    "shakopeemn.gov",
    "cfb.mn.gov",
    "www.osa.state.mn.us",
    "www.leg.mn.gov",
    "www.revisor.mn.gov",
    "www.auditor.leg.state.mn.us",
    "burnsville.civicweb.net",
    "savagetv.cityofsavage.com",
    "shakopeemn.granicus.com",
    "www.minneapolismn.gov",
    "lims.minneapolismn.gov",
}


def record(kind, title, d, body, section, text, link=None, **kw):
    return dict(
        kind=kind,
        title=title,
        date=d,
        body=body,
        section=section,
        text=text,
        link=link,
        **kw,
    )


def legislators(raw, u):
    for card in soup(raw).select(".media-body"):
        m = re.fullmatch(r"(Rep|Sen)\. (.+?) District: (\d+[AB]?)", clean(card))
        if not m:
            continue
        number = re.search(r"(?:leg_id|id)=(\d+)", card.a["href"])
        if not number:
            continue
        chamber = "House of Representatives" if m[1] == "Rep" else "Senate"
        yield record(
            "Official",
            m[2],
            None,
            chamber,
            number[1],
            clean(card),
            u,
            position=chamber + " · District " + m[3],
            legId=number[1],
        )


def burn(raw, u):
    for name in soup(raw).select(".member-name"):
        if clean(name):
            yield record(
                "Official",
                clean(name),
                None,
                "City Council",
                clean(name),
                clean(name),
                u,
                member=clean(name).split()[-1],
                position="Listed council member",
            )

    for b in soup(raw).select("button[id*=MeetingButton]"):
        d = day(clean(b.div), "%d %b %Y")
        label = clean(b.select("div")[-1])
        link = u.split("?")[0] + "?Id=" + b["id"].split("Button")[-1]
        yield record("Meeting", label, d, "City Council", b["id"], clean(b), link)


def savage(raw, u):
    for a in soup(raw).select('a[href*="/show/"]'):
        t = clean(a)
        m = re.match(r"(.+?) - (\d+/\d+/\d\d)\b", t)
        if not m:
            continue
        d = day(m[2], "%m/%d/%y")
        if "Council" in m[1] or "Commission" in m[1]:
            yield record(
                "Video" if d <= str(today) else "Meeting",
                m[1],
                d,
                m[1],
                a["href"],
                t,
                urljoin(u, a["href"]),
            )


def shakopee(raw, u):
    for row in soup(raw).select("tr"):
        m = re.search(r"Meeting Name, (.*?) Date, (\w+ \d+, \d{4})", clean(row))
        if not m:
            continue
        d = day(m[2], "%b %d, %Y")
        for a in row.select("a[href]"):
            if "Viewer.php" in a["href"]:
                kind = "Minutes" if "Minutes" in a["href"] else "Agenda"
                yield record(
                    kind,
                    m[1] + " " + kind.lower(),
                    d,
                    m[1],
                    clean(a),
                    clean(row),
                    urljoin(u, a["href"]),
                    group=m[1] + d,
                )


def meetings(raw, u):
    for a in soup(raw).select("table a[href]"):
        if not re.match(
            "/(marked-agenda|agenda|download/committee-report)/", a["href"]
        ):
            continue
        kind = "Minutes" if "download" in a["href"] else "Agenda"
        d = day(clean(a), "%b %d, %Y")
        yield record(
            kind,
            "City Council " + kind.lower(),
            d,
            "City Council",
            a["href"],
            clean(a.find_parent("tr")),
            urljoin(u, a["href"]),
            group="Council" + d,
        )


def people(raw, u):
    for a in soup(raw).select('a[href*="/members/ward-"]'):
        m = re.fullmatch(r"(Ward \d+) - (.+)", clean(a))
        if m:
            yield record(
                "Official",
                m[2],
                None,
                "City Council",
                m[1],
                clean(a),
                urljoin(u, a["href"]),
                member=m[2].split()[-1],
                position="Council member · " + m[1],
            )


def laws(raw, u):
    for tr in soup(raw).select("tr"):
        a = tr.select("td a")
        if len(a) != 2 or "Chapter" not in clean(a[0]):
            continue
        d = day(clean(tr.select("td")[2]))
        if inside(d):
            yield record(
                "Session law",
                clean(a[0]) + " · " + clean(a[1]),
                d,
                "Minnesota Legislature",
                clean(a[0]),
                "Presented to governor · " + clean(tr),
                urljoin(u, a[0]["href"]),
                group=clean(a[1]) + d[:4],
                bill=urljoin(u, a[1]["href"]),
            )


def bill(raw, u):
    b = soup(raw)
    h = next(x for x in b.select("h2") if clean(x) == "Description")
    t = clean(h.find_next("p"))
    num = clean(b.select_one("h1.card-title")).replace(" ", "")
    dates = re.findall(r"\d\d/\d\d/\d{4}", clean(b.select_one("table.actions")))
    authors = [clean(a) for a in b.select(".author a")]
    versions = list(
        dict.fromkeys(
            a["href"]
            for a in b.select('a[href*="/versions/"]')
            if re.search(r"/versions/\d+/$", a["href"])
        )
    )
    yield record(
        "Bill",
        num + " · " + t,
        day(dates[0], "%m/%d/%Y"),
        "Minnesota Legislature",
        num,
        t + " Authors listed: " + ", ".join(authors),
        u,
        group=num + u.split("/")[5],
        versions=versions,
        authors=authors,
        authorIds=[
            m[1]
            for a in b.select(".author a[href]")
            if (m := re.search(r"(?:profile/|leg_id=)(\d+)$", a["href"]))
        ],
    )


def amendment(raw, u):
    b = soup(raw)
    text = "\n".join(clean(x) for x in b.select(".bill_title,.bill_section"))
    summary = clean(b.select_one(".bill_title"))
    if not summary:
        return
    excerpt = not (80 < len(text) < 40000 and safe(text))
    if excerpt:
        text = summary
    if re.search(r"@|\b\d{3}-\d{3}-\d{4}\b", text):
        return
    when = next(
        (
            re.search(r"Posted on (\d+/\d+/\d+)", clean(tr))
            for tr in b.select("table tr")
            if tr.a and tr.a.get("href") == u
        ),
        None,
    )
    if text:
        yield record(
            "Bill version",
            clean(b.title).split(" - ")[0],
            day(when[1], "%m/%d/%Y") if when else None,
            "Minnesota Legislature",
            "Bill title only" if excerpt else "Bill text",
            text,
            u,
            sequence=int(u.rstrip("/").split("/")[-1]),
            summary=summary,
            excerpt=excerpt,
            group=next(x["group"] for x in current() if u in x.get("versions", [])),
        )


def audits(raw, u):
    for a in soup(raw).select("a[href]"):
        if re.match(r"(fad|ped|sreview)/\d{4}/", a["href"]):
            t = " ".join(str(a.next_sibling).replace("\ufffd", " ").split()).strip("()")
            if re.fullmatch(r"\w+ \d+, \d{4}", t):
                yield record(
                    "Audit",
                    clean(a),
                    day(t),
                    "Office of the Legislative Auditor",
                    "Recently released",
                    clean(a) + " · " + t,
                    urljoin(u, a["href"]),
                )


def findings(raw, u):
    b = soup(raw)
    for h in b.select("h4"):
        if re.fullmatch("(Finding|Concern)( [0-9]+)?", clean(h)):
            t = clean(h.find_next_sibling())
            if safe(t):
                yield record(
                    "Finding",
                    clean(h) + " · " + clean(b.title).split(" - ")[0],
                    None,
                    "Office of the Legislative Auditor",
                    clean(h),
                    t,
                    u,
                )


def rows(raw):
    return csv.reader(io.StringIO(raw.decode("utf-8-sig")))


contract = re.compile(
    r"^Authorizing a contract with (.{2,88}?)\,? in the amount of \$([\d,]+(?:\.\d\d)?)(?=[,. ]|$)"
)


def actions(raw, u):
    for f, n, d, t in list(rows(raw))[1:]:
        m = contract.match(t)
        if not inside(d) or not m or t.count("$") != 1 or "|" in t or not safe(t):
            continue
        vendor = m[1].rstrip(",")
        yield record(
            "Contract",
            vendor,
            d,
            "City Council",
            n,
            t,
            lims + "/file/" + f,
            group=f,
            vendor=vendor,
            amount=cents(m[2]),
            stage="Authorized",
            year=d[:4],
        )


def acts(raw, u):
    for x in list(rows(raw))[1:]:
        n, d = x[:2]
        if not inside(d):
            continue
        kind = "Resolution" if len(x) == 6 else "Ordinance"
        t = x[2 if len(x) == 6 else 3]
        if not safe(t) or not re.search(
            "property tax levies, payable|fixing the maximum amounts to be expended|Six-Year Capital Program|General Appropriation Resolution|City budget|climate action|clean energy|Title [0-9]+ of the Minneapolis Code",
            t,
            re.I,
        ):
            continue
        if not re.fullmatch(r"\d{4}-\d+", x[-2]):
            continue
        yield record(
            kind,
            t[:110].rsplit(" ", 1)[0] + "…" if len(t) > 110 else t,
            d,
            "City Council",
            n,
            t,
            lims + "/file/" + x[-2],
            group=x[-2],
            authors=[x[-3]],
        )


def public_motion(t):
    return safe(t) and not re.search(
        r"\b\d{2,6}\s+(?:[A-Z]|\d+(?:st|nd|rd|th))|(?:[Aa]ppoint|reappoint|lawsuit|legal settlement|litigation|lawsuit|personnel|claim|license|permit|business|plaintiff|appeal|tenant|complaint|employee|properties|housing loan|application|land sale|easement|mortgage|workers.comp|suspension|hearing|variance|injury|allegation|individual|resident|assessments?)\b",
        t,
        re.I,
    )


def votes(raw, u):
    # A monthly council-only export avoids the incomplete annual export.
    groups = defaultdict(list)
    prior = {
        (r["date"], r["group"], r["section"]): r
        for r in current()
        if r["kind"] == "Vote" and r["place"] == M
    }
    lines = {}
    for line, (body, d, f, t, m, name, typ, v, result) in enumerate(
        list(rows(raw))[1:], 2
    ):
        if (
            body != "City Council"
            or typ != "Roll Call"
            or not inside(d)
            or not re.fullmatch(r"\d{4}-\d+", f)
        ):
            continue
        if d[:7] != url_month(u):
            continue
        groups[d, f, t, m, result].append((name, v))
        lines.setdefault((d, f, t, m, result), line)
    for (d, f, t, m, result), pairs in groups.items():
        roll = dict(pairs)
        if len(pairs) != len(roll) or not all(
            re.fullmatch(r"[\w ’.'-]{1,50}", n)
            and v in ("Absent", "Aye", "Nay", "Abstain", "Recused")
            for n, v in pairs
        ):
            raise ValueError("Ambiguous vote")
        section = f + " · " + digest(m)[:10]
        old = prior.get((d, f, section))
        if old and not old["votes"].items() <= roll.items():
            raise ValueError("Review conflicting or incomplete returns")
        # Restrict publication to previously reviewed excerpts or administrative topics.
        public = bool(old and not old.get("restricted")) or bool(
            public_motion(t + " " + m)
            and re.search(
                r"\b(budget|appropriation|policy|ordinance|climate|department|infrastructure|equipment|transportation|funding|capital improvement|revenue|public works|grant agreement|procurement|fleet|strategic plan|fiscal year|audit|pension|city charter)\b",
                m,
                re.I,
            )
        )
        kw = {}
        if old and old.get("event"):
            kw.update(event=old["event"], rollSourceHash=old["rollSourceHash"])
        kw["csvRow"] = lines[d, f, t, m, result]
        if not public:
            kw.update(restricted=True)
            prefix = next(
                (
                    w
                    for w in [
                        "business license",
                        "liquor license",
                        "license",
                        "permit",
                        "appointment",
                        "contract amendment",
                        "contract",
                        "ordinance",
                        "resolution",
                        "grant agreement",
                        "settlement",
                        "public hearing",
                        "application",
                        "bid",
                        "consent agenda",
                        "assessment",
                        "agreement",
                        "budget",
                        "purchase",
                        "funding",
                        "donation",
                        "zoning",
                    ]
                    if re.search(r"\b" + w + r"\b", m, re.I)
                ),
                None,
            )
            if prefix:
                kw["topic"] = prefix.capitalize()

        yield record(
            "Vote",
            t if public else f"Council file {f}",
            d,
            "City Council",
            section,
            m if public else f"{body} · {f} · {typ} · {result}",
            old["link"] if old else u,
            group=f,
            votes=roll,
            outcome=result,
            motionHash=digest(m),
            **kw,
        )


def url_month(u):
    return str(
        date.fromisoformat(re.search(r"fromDate=([\d-]+)", u)[1]) + timedelta(days=1)
    )[:7]


def monthly(low):
    hi = (low + timedelta(days=32)).replace(day=1)
    return f"{lims}/reports/vote-record?handler=Csv&sort=CommitteeName&committeeId=16&fromDate={low-timedelta(days=1)}&toDate={hi}"


def procurement(raw, u):
    for f, n, d, t in list(rows(raw))[1:]:
        if not inside(d) or t.count("$") != 1 or "|" in t or not safe(t):
            continue
        match = re.match(
            r"Accepting the (?:low |lowest responsive and responsible |sole |single )?bid of (.{2,100}?),? (?:submitted on Event (?:No\. )?\d+,? )?in the amount of \$([\d,]+(?:\.\d\d)?)",
            t,
            re.I,
        )
        if not match:
            continue
        vendor = re.split(r", submitted (?:on|for) Event", match[1])[0].rstrip(",")
        yield record(
            "Award",
            vendor,
            d,
            "City Council",
            n,
            t,
            u,
            group=f,
            stage="Awarded",
            year=d[:4],
            amount=cents(match[2].rstrip(",")),
            vendor=vendor,
        )


cfb = "https://cfb.mn.gov/reports-and-data/self-help/data-downloads/campaign-finance/?download=-1315784544"
city_budget = "https://www.osa.state.mn.us/media/uecjlvaa/cibudget_26_report.pdf"


def disclosures(raw, u):
    groups = defaultdict(list)
    for x in csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))):
        if (
            x["Type"] != "Campaign Expenditure"
            or x["Entity type"] != "PCC"
            or not x["Year"].isdigit()
        ):
            continue
        if not start.year <= int(x["Year"]) <= min(end.year, today.year):
            continue
        if not x["Date"].startswith(x["Year"] + "-"):
            continue
        date.fromisoformat(x["Date"])
        groups[x["Year"], x["Committee reg num"]].append(
            (x["Committee name"], x["Date"], Decimal(x["Amount"]))
        )
    for (yr, num), g in groups.items():
        if (
            len({x[0] for x in g}) != 1
            or not num.isdigit()
            or not safe(g[0][0])
            or "\ufffd" in g[0][0]
        ):
            continue
        total = sum(x[2] for x in g) * 100
        if not total.is_finite() or total < 0 or total != int(total):
            continue
        dates = sorted(x[1] for x in g)
        yield record(
            "Campaign",
            g[0][0],
            dates[-1],
            "Campaign Finance and Public Disclosure Board",
            f"PCC {num} · {yr}",
            f"Committee {num} · {yr} · Campaign Expenditure · {len(g)} itemized rows from {dates[0]} through {dates[-1]}. Sum of the Amount column. This covers reported campaign activity only. It excludes other types of disbursement.",
            u,
            stage="Campaign expenditure",
            year=yr,
            amount=int(total),
            entries=len(g),
        )


def municipal(raw, u, city):
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        published = day(re.search(r"Published (\w+ \d+, \d{4})", pdf[0].get_text())[1])
        for page in pdf:
            m = re.search(
                r"Name of City:\s*" + city + r"\s*\n(.*?)(?=Name of City:|$)",
                page.get_text(),
                re.S,
            )
            if not m:
                continue
            block = m[1]
            if not re.search(r"2025 Revised\s+2026", block):
                raise ValueError("Review budget year")
            funds = " ".join(block.splitlines()[0].split())
            part = block.split("Current Expenditures\n", 1)[1]
            for label, v1, v2 in re.findall(
                r"(?m)^ *([A-Za-z][^\n]*)\n(\$?[\d,]+|---)\n(\$?[\d,]+|---)\n", part
            ):
                for year, stage, value in [
                    ("2025", "Revised budget", v1),
                    ("2026", "Adopted budget", v2),
                ]:
                    if value == "---":
                        continue
                    yield record(
                        "City budget",
                        label.strip(),
                        published,
                        "Office of the State Auditor",
                        f"Page {page.number+1} · {city} · {label.strip()} · {year}",
                        f"{city} · {funds}\n{label.strip()}\n2025 revised budget {v1}\n2026 budget {v2}",
                        u + "#page=" + str(page.number + 1),
                        year=year,
                        amount=cents(value),
                        stage=stage,
                        group=city + label.strip(),
                    )
            break


def reports(raw, u):
    for a in soup(raw).main.select("a[href]"):
        title = clean(a)
        if not re.match(
            r"202[56] (?:Annual Comprehensive Financial Report|(?:First|Second|Third|Fourth) Quarter Financial Status Report)",
            title,
        ):
            continue
        yield record(
            "Financial report",
            title,
            None,
            "Finance & Property Services",
            title,
            title,
            urljoin(u, a["href"]),
            year=title[:4],
        )


def broadcast(raw, u, item):
    for a in soup(raw).select('a[href*="seekto="]'):
        t = clean(a)
        if not public_motion(re.sub(r"\b20\d\d\b", "", t)) or not re.search(
            "budget|tax levy|capital improvement|financial report|audit|public works|equipment|comprehensive plan|street improvement|procurement|utility rates|ordinance amending",
            t,
            re.I,
        ):
            continue
        yield record(
            "Agenda item",
            t,
            item["date"],
            item["body"],
            a["href"],
            t,
            urljoin(u, a["href"]),
            group=item["id"],
        )


def shakopee_votes(raw, u, item):
    if raw.startswith(b"%PDF"):
        return
    text = clean(soup(raw))
    pat = r"((?:Council Member|Mayor) [\w-]+ made a motion to (.{3,340}?),? second(?:ed)? by (?:Council Member|Mayor) [\w-]+ and the motion (passed|failed)\. (\d+)\s*-\s*(\d+))"
    for m in re.finditer(pat, text, re.I):
        desc = m[2].strip(", ")
        if (
            not public_motion(desc)
            or "motion to" in desc
            or not re.search(
                r"budget|resolution|levy|ordinance|consent agenda|financial|audit|approve (?:the )?agenda|capital improvement|equipment",
                desc,
                re.I,
            )
        ):
            continue
        yield record(
            "Motion",
            desc,
            item["date"],
            "City Council",
            "Motion · " + digest(m[1])[:12],
            m[1],
            u,
            group=item["id"],
            outcome=f"{m[3].capitalize()} {m[4]}–{m[5]}",
        )


def burn_actions(raw, u, item):
    with pymupdf.open(stream=raw, filetype="pdf") as document:
        seen = set()
        for pg in document:
            t = " ".join(pg.get_text().split())
            for m in re.finditer(
                r"((?:Motion|Moved) by [\w-]+, seconded by [\w-]+, to (.{4,300}?) Ayes: (.{3,90}?) Motion carried (\d+)-0)\b",
                t,
            ):
                desc = m[2]
                names = m[3].replace("and ", "").split(", ")
                if (
                    not public_motion(desc)
                    or "Motion" in desc
                    or len(set(names)) != int(m[4])
                    or not all(re.fullmatch("[A-Za-z-]+", name) for name in names)
                ):
                    continue
                if desc in seen:
                    continue
                seen.add(desc)
                yield record(
                    "Vote",
                    desc,
                    item["date"],
                    "City Council",
                    f"Page {pg.number+1} · " + digest(desc)[:12],
                    m[1],
                    u,
                    group=item["id"],
                    votes=dict.fromkeys(names, "Aye"),
                    outcome="Carried",
                )
            for m in re.finditer(
                r"(RESOLUTION|ORDINANCE) NO\.\s*(\d{2}-\d{3,5}|\d{3,5})\b", t
            ):
                label = m[1].title() + " " + m[2]
                if label in seen:
                    continue
                seen.add(label)
                yield record(
                    m[1].title(),
                    label,
                    item["date"],
                    "City Council",
                    f"Page {pg.number+1} · {label}",
                    m[0],
                    u,
                    group=item["id"],
                )


osa_data = "https://www.osa.state.mn.us/media/x30lkoud/cired_23_data.xlsx"
perf = {B: "gcybr1aq/burnsville", H: "rzygoal5/shakopee", S: "jyogln0y/savage"}


def performance(raw, u, city):
    import os

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        page = doc[0]
        t = " ".join(
            (
                page.get_text()
                or page.get_text(
                    textpage=page.get_textpage_ocr(
                        language="eng",
                        tessdata=os.environ.get("TESSDATA_PREFIX", ".cache/tess"),
                        dpi=185,
                        full=True,
                    )
                )
            ).split()
        )
        when = re.search(r'(\d{1,2})(?:st|nd|rd|th|["”])? day of (\w+),? (20\d\d)', t)
        number = re.search(r"RESOLUTION (?:NO\. )?([R\d][\d -]{4,}|R\d+-\d+)", t)
        if not when or not number or city not in t or "PERFORMANCE MEASUR" not in t:
            return
        d = day(f"{when[2]} {when[1]}, {when[3]}")
        label = "Resolution " + number[1].replace(" ", "")
        yield record(
            "Performance report",
            label + " · Performance measures",
            d,
            "City Council",
            "Page 1",
            t[: t.find("WHEREAS")].strip(),
            u,
            group=label,
        )
        mayor = re.search(r"([\w]+ (?:[A-Z]\. )?[\w]+), Mayor", t)
        if mayor and city == H:
            yield record(
                "Official",
                mayor[1],
                d,
                "City Council",
                "Page 1 · signature",
                mayor[0],
                u,
                position="Mayor at signing",
                group=label,
            )


def history_funds(raw, u, city):
    import zipfile
    from xml.etree import ElementTree as ET

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 160000000:
            raise ValueError("Large workbook")
        strings = [
            "".join(s.itertext()) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))
        ]
        for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iterfind(
            ".//{*}row"
        ):
            cells = {
                re.match("[A-Z]+", c.get("r"))[0]: (
                    strings[int(c.findtext("{*}v"))]
                    if c.get("t") == "s"
                    else c.findtext("{*}v")
                )
                for c in row.findall("{*}c")
            }
            if row.get("r") == "1":
                head = cells
            if (
                cells.get("B") != city
                or cells.get("H") != "2023"
                or cells.get("D") != "City"
            ):
                continue
            for col, name in head.items():
                if (
                    name
                    not in (
                        "Total Current Expenditures",
                        "Total Expenditures",
                        "Total Expenditures & Other Uses",
                    )
                    or cells.get(col) is None
                ):
                    continue
                amount = Decimal(cells[col])
                if amount < 0:
                    continue
                yield record(
                    "City finances",
                    name,
                    None,
                    "Office of the State Auditor",
                    "Governmental Funds · " + col + row.get("r"),
                    f"{city} · {cells['H']} · {cells['F']} · {name} · {amount}",
                    u,
                    amount=int((amount * 100).quantize(Decimal("1"))),
                    year="2023",
                    stage="Reported actual",
                    group=city + " government funds 2023",
                )
            break


def financial_data(raw, u, item):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        annual = "Annual" in item["title"]
        for page in doc:
            t = " ".join(page.get_text().replace("\x03", " ").split())
            if annual:
                if (
                    "GENERAL FUND CITY OF MINNEAPOLIS" not in t[:95]
                    or "(In Thousands)" not in t
                    or "Original Final Actual" not in t
                ):
                    continue
                asof = day(re.search(r"Year Ended (\w+ \d+, \d{4})", t)[1])
                basis = [
                    "Annual original budget",
                    "Annual final budget",
                    "Annual actual",
                ]
                scale = 100000
            else:
                m = re.search(r"General Fund Report (\w+ \d+, \d{4})", t)
                if not m or not re.search(
                    "Original Budget (Current|Final) Budget Year.to.Date Actual", t
                ):
                    continue
                asof = day(m[1])
                basis = [
                    "Quarterly original budget",
                    "Quarterly revised budget",
                    "Unaudited year to date",
                ]
                scale = 100
            values = re.search(
                r"Total [Ee]xpenditures\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)",
                t,
            )
            if not values:
                continue
            for i, stage in enumerate(basis, 1):
                amount = int(values[i].replace(",", "")) * scale
                yield record(
                    "General Fund",
                    "Total expenditures · " + item["title"],
                    asof,
                    "Finance & Property Services",
                    f"PDF page {page.number+1} · {stage}",
                    f"{item['title']}\nGeneral Fund · {'thousands of dollars' if annual else 'dollars, unaudited'}\n"
                    + " / ".join(basis)
                    + "\n"
                    + values[0],
                    u + "#page=" + str(page.number + 1),
                    group=item["id"],
                    stage=stage,
                    year=asof[:4],
                    amount=amount,
                )
            break
        cover = " ".join(doc[0].get_text().replace("\x03", " ").split())
        if "Third Quarter 2026" in cover:
            heading = re.search(
                r"General Fund For the (\w+) Quarter Ending September 30, 2026",
                " ".join(doc[5].get_text().split()),
            )
            if heading and heading[1] != "Third":
                yield record(
                    "Document difference",
                    "Quarter labels differ in the General Fund report",
                    "2026-09-30",
                    "Finance & Property Services",
                    "PDF pages 1 and 6",
                    f"Page 1 · Third Quarter 2026\nPage 6 · {heading[0]}\nThe headings use different quarter numbers. The table on PDF page 11 is dated September 30. This comparison concerns labels only.",
                    u + "#page=6",
                    group=item["id"],
                )


directories = read(Path("directories.json"), {})


def indexed(raw, u):
    for item in json.loads(raw)["items"]:
        if item["name"] == "Matt Lehman":
            continue
        yield record(
            "Official",
            item["name"],
            None,
            "City Council",
            item["name"],
            item["role"] + " · " + item["name"],
            u,
            member=item["name"].split()[-1],
            position=item["role"],
        )


def release(raw, u):
    main = soup(raw).main
    t = clean(main)
    d = day(re.search(r"December \d+, 2026", t)[0])
    excerpt = clean(main.p)
    kw = {}
    if "trackingreport" in u:
        excerpt = re.search(r"The current four-year term.*?office\.", t)[0]
    else:
        kw["group"] = "2026-00942"
        if "approves-budget" in u:
            excerpt += " " + clean(main.select("p")[1])
            kw["reported"] = re.search(r"bringing the levy to ([\d.]+)%", excerpt)[1]
    yield record(
        "Press release",
        clean(main.h1),
        d,
        "City Council",
        "City Council news",
        excerpt,
        u,
        **kw,
    )


bulletin_feed = (
    "https://content.govdelivery.com/accounts/MPLS/widgets/MPLS_WIDGET_810/0.json"
)


def bulletin_list(raw, u):
    # Parse the city's public bulletin widget as data. Never evaluate JavaScript.
    match = re.fullmatch(rb"GDWidgets\[0\]\.update\((\[.*\])\);?", raw.strip(), re.S)
    if not match:
        raise ValueError("Unexpected archive format")
    for item in json.loads(match[1]):
        url = item["href"]
        if not re.fullmatch(
            r"https://content\.govdelivery\.com/bulletins/gd/MPLS-[a-f0-9]+\?wgt_ref=MPLS_WIDGET_810",
            url,
        ):
            continue
        d = day(item["pub_date"].split()[0], "%m/%d/%Y")
        t = item["subject"]
        if not inside(d) or not re.match(
            r"Council Wrapped|City Council approves .*budget", t
        ):
            continue
        yield record(
            "Council bulletin",
            t,
            d,
            "City Council",
            "Council News Bulletin archive",
            t,
            url,
            **({"group": "2026-00942"} if "budget for 2027" in t else {}),
        )


def bulletin_files(raw, u, item):
    b = soup(raw)
    published = re.search(
        r"City of Minneapolis sent this bulletin at (\d+/\d+/\d+)", clean(b)
    )
    if not published or day(published[1], "%m/%d/%Y") != item["date"]:
        raise ValueError("Bulletin date")
    refs = set()
    differences = []
    for n, a in enumerate(b.select("a[href]"), 1):
        match = re.fullmatch(
            r"https://lims.minneapolismn.gov/file/(\d{4}-\d{5})/?",
            a["href"].split("?")[0],
            re.I,
        )
        label = re.search(r"\b(\d{4}-\d{5})\b", clean(a))
        if not match or not label:
            continue
        if label[1] == match[1]:
            refs.add(label[1])
        else:
            differences.append(f"Link {n} · label {label[1]} · destination {match[1]}")
    if refs:
        yield record(
            "File references",
            item["title"] + " · Council files",
            item["date"],
            "City Council",
            "Matching link labels and destinations",
            "File numbers in this bulletin match the destination URLs. A reference does not establish approval.\n"
            + "\n".join(sorted(refs)),
            u,
            refs=sorted(refs),
            group=item["id"],
        )
    if differences:
        yield record(
            "Document difference",
            "File number and destination differ · " + item["title"],
            item["date"],
            "City Council",
            "Links in source order",
            "Compare the file number printed on each link with the number in its URL. The intended destination is uncertain.\n"
            + "\n".join(differences),
            u,
            group=item["id"],
        )


def bulletins():
    for item in sync(
        M, "City Council News Bulletin", bulletin_feed, bulletin_list, "JSONP", True
    ):
        if item["title"].startswith("Council Wrapped"):
            sync(
                M,
                "Bulletin files · " + item["date"],
                item["link"],
                lambda raw, u: bulletin_files(raw, u, item),
            )


def supplements():
    bulletins()
    for city in [S, H]:
        sync(
            city,
            "Council directory snapshot",
            directories[city]["url"],
            indexed,
            "Indexed directory",
        )
    for slug in [
        "counciltrackingreport",
        "city-council-approves-budget",
        "budget-amendments",
        "city-council-budget-markup-day1",
        "city-council-budget-markup-day2",
    ]:
        sync(
            M,
            "Council news · " + slug,
            "https://www.minneapolismn.gov/news/2026/december/" + slug + "/",
            release,
        )


def more_sources():
    supplements()
    for city in [B, S, H, M]:
        sync(
            city,
            "2023 governmental funds",
            osa_data,
            lambda raw, u: history_funds(raw, u, city),
            "XLSX",
        )
        if city in perf:
            sync(
                city,
                "Performance measures",
                "https://www.osa.state.mn.us/media/"
                + perf[city]
                + "2026resolutionresults.pdf",
                lambda raw, u: performance(raw, u, city),
                "OCR" if city == H else "PDF text",
            )

    for city in [B, S, H, M]:
        sync(
            city,
            "Summary budgets · 2025 and 2026",
            city_budget,
            lambda raw, u: municipal(raw, u, city),
            "PDF text",
        )
    sync(MN, "Candidate committee expenditures", cfb, disclosures, "CSV", True)
    for kind in ("quarterly-financial-reports", "annual-financial-report"):
        sync(
            M,
            kind,
            "https://www.minneapolismn.gov/government/departments/finance/reports/"
            + kind
            + "/",
            reports,
        )
    for item in list(current()):
        if args.city and item["place"] != args.city:
            continue
        if item["kind"] == "Financial report":
            sync(
                M,
                item["title"],
                item["link"],
                lambda raw, u: financial_data(raw, u, item),
                "PDF text",
            )
        if (
            item["kind"] == "Audit"
            and "/fad/" in item["link"]
            and "fad26-06" not in item["link"]
        ):
            sync(MN, item["title"], item["link"], findings)
        if (
            not item["date"]
            or not inside(item["date"])
            or item["body"] != "City Council"
        ):
            continue
        parser = {
            (B, "Minutes"): burn_actions,
            (H, "Minutes"): shakopee_votes,
            (S, "Video"): broadcast,
        }.get((item["place"], item["kind"]))
        if not parser:
            continue
        if not args.refresh and any(
            r.get("group") == item["id"]
            and r["source"] == item["link"]
            and (
                datetime.now(timezone.utc) - datetime.fromisoformat(r["retrieved"])
            ).days
            < 14
            for r in current()
        ):
            continue
        sync(
            item["place"],
            "Council detail · " + item["date"],
            item["link"],
            lambda raw, u: parser(raw, u, item),
            "PDF text" if item["place"] == B else "HTML",
        )


def press(raw, u):
    b = soup(raw).main
    p = next(clean(x) for x in b.select("p") if "said Mayor Frey" in clean(x))
    d = day(re.search(r"August \d+, 2026", clean(b))[0])
    yield record(
        "Statement",
        clean(b.h1),
        d,
        "Office of the Mayor",
        "Budget address",
        p,
        u,
        speaker="Mayor Frey",
        context=clean(b.select_one("p")),
        group="budget2027",
    )


levies = [
    lims + "/download/metadata/42059/2025R-448_Id_42059.pdf",
    lims + "/download/metadata/46959/2026R-489_Id_46959.pdf",
]
appropriation = lims + "/download/metadata/46971/2026R-490_Id_46971.pdf"


def levy(raw, u):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        front = " ".join(doc[0].get_text().split())
        table = " ".join(doc[1].get_text().split()).split("Be It Further")[0]
        stamp = re.search(r"Passage: (\w+ \d+, \d{4})", front)
        yr = re.search(r"payable in (20\d\d)", front)[1]
        values = [cents(v) for v in re.findall(r"\$[\d,]+\.\d\d", table)]
        if (
            len(values) != 10
            or sum(values[:-1]) != values[-1]
            or "CERTIFIED LEVY AMOUNT" not in table
        ):
            raise ValueError("Levy reconciliation failed")
        yield record(
            "Levy",
            "Certified city levy payable in " + yr,
            day(stamp[1], "%b %d, %Y"),
            "City Council",
            "Page 2 · certified levy total",
            table,
            u + "#page=2",
            amount=values[-1],
            year=yr,
            stage="Certified levy",
            group=re.search(r"File No. (\d+-\d+)", front)[1],
        )


def proposal(raw, u):
    b = soup(raw).main
    t = next(
        clean(x) for x in b.select("p") if "property tax levy increase" in clean(x)
    )
    yield record(
        "Proposal",
        "2027 city budget proposal",
        day(re.search(r"August \d+, 2026", clean(b))[0]),
        "Office of the Mayor",
        "Budget address · proposal",
        t,
        u,
        group="2026-00942",
    )


def budget_events(raw, u):
    t = clean(soup(raw).main).split("Resolution 2026R-490")[1].split("4. Passage")[0]
    for event in [
        "Vetoed by Mayor",
        "Veto overridden by City Council",
        "Published and effective",
    ]:
        d = day(re.search(r"(\w+ \d+, \d{4}) " + event, t)[1])
        if "overridden" not in event:
            yield record(
                "Milestone",
                "2027 spending limits · " + event,
                d,
                "City of Minneapolis",
                "2026R-490 · " + event,
                event,
                u,
                group="2026-00942",
            )


def scan(raw, u):
    import os

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        page = doc[1]
        t = page.get_text() or page.get_text(
            textpage=page.get_textpage_ocr(
                language="eng",
                tessdata=os.getenv("TESSDATA_PREFIX", ".cache/tess"),
                dpi=180,
                full=True,
            )
        )
        phrase = 'That this resolution may be cited as the "2027 General Appropriation Resolution."'
        if phrase in " ".join(t.split()):
            yield record(
                "Budget",
                "2027 General Appropriation Resolution",
                None,
                "City Council",
                "Page 2 · footnote 3",
                phrase,
                u + "#page=2",
                group="2026-00942",
            )


def finances(raw, u):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        cover = doc[0].get_text()
        d = day(re.search(r"December \d+, 2025", cover)[0])
        yield record(
            "Budget",
            "2026 adopted budget",
            d,
            "City of Minneapolis",
            "Cover",
            cover.strip(),
            u,
            group="budget2026",
        )
        for page in doc:
            t = page.get_text()
            m = re.search(
                r"([^\n]+) expenses by fund \(2023-2026\)\n2023 Actual\n2024 Actual\n2025 Adopted Budget\n2026 Adopted Budget\n.*?\nTOTAL\n((?:\$[\d,]+\n){4})",
                t,
                re.S,
            )
            if not m:
                continue
            for yr, val in enumerate(m[2].splitlines(), 2023):
                stage = "Actual" if yr < 2025 else "Adopted"
                yield record(
                    "Department",
                    m[1],
                    d,
                    "City of Minneapolis",
                    f"Page {page.number+1} · {yr}",
                    m[0].strip(),
                    u + "#page=" + str(page.number + 1),
                    year=str(yr),
                    stage=stage,
                    amount=cents(val),
                    group="budget2026",
                )


def inside(d):
    return str(start) <= d <= str(end)


def current():
    return [v[-1] for v in history.values()]


def merge(v, r):
    # Rotating markup and response timestamps are not roll-call changes.
    def fields(row):
        return {
            k: v
            for k, v in row.items()
            if k
            not in ("hash", "version", "retrieved", "documentHash", "rollSourceHash")
        }

    if v and (v[-1]["hash"] == r["hash"] or fields(v[-1]) == fields(r)):
        return False
    r["version"] = len(v) + 1
    v.append(r)
    return True


def sync(place, label, url, parse, method="HTML", force=False):
    if args.city and args.city != place:
        return []
    key = digest([place, label, url])[:16]
    old = health.get(key, {})
    info = dict(old, place=place, label=label, url=url, attempt=now(), failed=0)
    health[key] = info
    try:
        headers = {}
        if (
            not force
            and not args.refresh
            and not args.year
            and old.get("status") == "Collected"
        ):
            if old.get("etag"):
                headers["If-None-Match"] = old["etag"]
            if old.get("modified"):
                headers["If-Modified-Since"] = old["modified"]
        cache = Path(".cache") / sha(url.encode())
        if method == "Indexed directory":
            raw = json.dumps(
                directories[place], sort_keys=True, ensure_ascii=False
            ).encode()
            stamp = "2027-01-01T03:20:27+00:00"
        elif method == "Rendered HTML":
            raw = parse.capture()
            stamp = now()
        elif args.local and cache.exists():
            raw = cache.read_bytes()
            stamp = datetime.fromtimestamp(
                cache.stat().st_mtime, timezone.utc
            ).isoformat(timespec="seconds")
        else:
            if urlparse(url).hostname in denied:
                info.update(status="Deferred after host denial (403)", failed=0)
                return []
            res = fetch(url, headers)
            if res.status_code == 304:
                info.update(success=now(), status="Collected")
                return [x for x in current() if x["source"] == url]
            raw = res.content
            if args.local and res.ok:
                cache.write_bytes(raw)
            stamp = now()
            info.update(
                etag=res.headers.get("ETag"), modified=res.headers.get("Last-Modified")
            )
        raw_hash = sha(raw)
        results = {}
        for r in parse(raw, url):
            if r["kind"] in [
                "Agenda",
                "Minutes",
                "Meeting",
                "Video",
                "Audit",
            ] and not inside(r["date"]):
                continue
            if r["kind"] == "Finding":
                r["date"] = next(
                    (a["date"] for a in current() if a["link"] == url), None
                )
            if not safe(r["title"]) and r["kind"] not in ("Bill", "Audit"):
                continue
            if (
                not r["link"]
                or urlparse(r["link"]).hostname not in hosts
                or not r["link"].startswith("https://")
            ):
                raise ValueError("Source link")
            r.update(place=place, method=method, source=url)
            id = digest(
                [
                    place,
                    r["kind"],
                    r["link"],
                    (
                        r["section"]
                        if (r["kind"] != "Official" or place != M)
                        and r["kind"]
                        in [
                            "Vote",
                            "Award",
                            "City budget",
                            "Campaign",
                            "Agenda item",
                            "Motion",
                            "City finances",
                            "General Fund",
                            "Contract",
                            "Resolution",
                            "Ordinance",
                            "Department",
                            "Finding",
                            "Proposal",
                            "Milestone",
                            "Official",
                        ]
                        else ""
                    ),
                    r["date"] if r["kind"] == "Vote" else "",
                ]
            )[:20]
            r.update(id=id, hash=digest(r), retrieved=stamp, documentHash=raw_hash)
            if id in results and results[id]["hash"] != r["hash"]:
                raise ValueError("Conflicting rows")
            results[id] = r
        if not results:
            if (
                label.startswith("Council detail")
                and len(raw) > 5000
                and (raw.startswith(b"%PDF") or b"City Council" in raw)
            ):
                info.update(status="No matching excerpts", failed=0, success=now())
                return []
            if (
                label == "Council calendar"
                and "Showing" not in clean(soup(raw).main)
                and "City Council meetings" in clean(soup(raw).main)
            ):
                info.update(status="Awaiting ingestion", failed=0)
                return []
            raise ValueError("No matching records")
        for id, r in results.items():
            merge(history.setdefault(id, []), r)
        ds = sorted(x["date"] for x in results.values() if x["date"])
        info.update(
            success=stamp,
            status="Indexed snapshot" if method == "Indexed directory" else "Collected",
            count=len(results),
            first=ds[0] if ds else None,
            last=ds[-1] if ds else None,
        )
        if (
            url in levies
            and args.archive
            and sha(raw) in read(Path("archive-permissions.json"), [])
        ):
            save_archive = Path("archive") / (sha(raw) + ".pdf")
            save_archive.parent.mkdir(exist_ok=True)
            save_archive.write_bytes(raw)
        return list(results.values())
    except Exception as e:
        if (
            isinstance(e, requests.HTTPError)
            and e.response is not None
            and e.response.status_code == 403
            and url.startswith(lims + "/")
        ):
            denied.add(urlparse(url).hostname)
            info.update(status="Host denied access (403)", failed=1)
            return []
        print(label, type(e).__name__, str(e)[:125], flush=True)
        info.update(
            status=(
                "Source temporarily unavailable"
                if isinstance(e, requests.RequestException)
                else "Data unavailable"
            ),
            failed=1,
        )
        return []


def collect():
    meetings_b = sync(
        B,
        "Council schedule",
        "https://burnsville.civicweb.net/Portal/MeetingInformation.aspx?type=16",
        burn,
        force=True,
    )
    if meetings_b:
        from burn_documents import documents

        documents(
            [r for r in meetings_b if r["kind"] == "Meeting"],
            sync,
            record,
            health,
            today,
            args.refresh,
        )
    sync(
        MN,
        "Legislator directory",
        "https://www.leg.mn.gov/leg/legislators",
        legislators,
    )
    for i in [5, 6, 7, 10, 11]:
        sync(
            S,
            "Meeting gallery " + str(i),
            "https://savagetv.cityofsavage.com/internetchannel/gallery/" + str(i),
            savage,
            force=True,
        )
    sync(
        H,
        "Council and boards",
        "https://shakopeemn.granicus.com/ViewPublisher.php?view_id=1",
        shakopee,
        force=True,
    )
    sync(
        M,
        "Council members",
        "https://www.minneapolismn.gov/government/city-council/members/",
        people,
    )
    for year in range(start.year, end.year + 1):
        sync(
            M,
            "Council calendar",
            f"{lims}/city-council/meetings?body=Council&year={year}&size=100",
            meetings,
            force=True,
        )
    sync(
        M,
        "Contracts",
        lims + "/reports/actions?handler=Csv&sort=FileNumber&dir=desc",
        actions,
        "CSV",
        True,
    )
    for name, path in [
        ("Resolutions", "resolutions?handler=Csv"),
        ("Ordinances", "ordinance/enacted?handler=EnactedCsv"),
    ]:
        sync(
            M,
            name,
            lims + "/reports/" + path + "&sort=CouncilApprovalDate&dir=desc",
            acts,
            "CSV",
            True,
        )
    for low in [
        date(y, m, 1)
        for y in range(start.year, min(today.year, end.year) + 1)
        for m in range(1, 13)
    ]:
        if low > today or (low + timedelta(days=32)).replace(day=1) <= start:
            continue
        sync(M, "Council roll calls " + str(low)[:7], monthly(low), votes, "CSV", True)
    sync(
        M,
        "Procurement awards",
        lims + "/reports/actions?handler=Csv&sort=FileNumber&dir=desc",
        procurement,
        "CSV",
        True,
    )
    sync(
        M,
        "Budget address",
        "https://www.minneapolismn.gov/news/2026/august/2027-budget/",
        press,
    )
    sync(
        M,
        "Budget proposal",
        "https://www.minneapolismn.gov/news/2026/august/2027-budget/",
        proposal,
    )
    sync(M, "2027 budget history", lims + "/file/2026-00942", budget_events)
    for url in levies:
        sync(M, "Certified levy", url, levy, "PDF text")
    sync(M, "2027 spending resolution", appropriation, scan, "OCR")
    sync(M, "Adopted budget", budget, finances, "PDF text")
    sync(
        MN, "Audit releases", "https://www.auditor.leg.state.mn.us/", audits, force=True
    )
    sync(
        MN,
        "Agriculture audit",
        "https://www.auditor.leg.state.mn.us/fad/2026/fad26-06.htm",
        findings,
    )
    for y in range(start.year, today.year + 1 if not args.year else start.year + 1):
        chapters = sync(
            MN, "Regular session " + str(y), f"{revisor}/laws/{y}/0/", laws, force=True
        )
        for item in chapters:
            if not args.refresh and any(
                x.get("group") == item["group"]
                and x["kind"] == "Bill"
                and (
                    datetime.now(timezone.utc) - datetime.fromisoformat(x["retrieved"])
                ).days
                < 14
                for x in current()
            ):
                continue
            sync(MN, item["title"], item["bill"], bill)
        pairs = [
            x for x in current() if x.get("versions") and x["group"].endswith(str(y))
        ]
        cached = {x["source"]: x for x in current() if x["kind"] == "Bill version"}
        for x in pairs:
            for link in x["versions"]:
                if (
                    not args.refresh
                    and link in cached
                    and "sequence" in cached[link]
                    and (
                        datetime.now(timezone.utc)
                        - datetime.fromisoformat(cached[link]["retrieved"])
                    ).days
                    < 14
                ):
                    continue
                sync(MN, x["section"] + " text", link, amendment)

    more_sources()


def export():
    import jsonschema

    validator = jsonschema.Draft202012Validator(
        json.loads(Path("schema.json").read_text())
    )
    db = sqlite3.connect(":memory:")
    db.execute("create table records(id text primary key, path text, metadata text)")
    chunks = defaultdict(dict)
    sources = {}
    rosters = {}
    for id, versions in history.items():
        for n, r in enumerate(versions, 1):
            validator.validate(r)
            datetime.fromisoformat(r["retrieved"])
            if r["date"]:
                date.fromisoformat(r["date"])
            assert r["version"] == n and id == r["id"] and r["place"] in places
            assert (
                digest(
                    {
                        k: v
                        for k, v in r.items()
                        if k
                        not in ("hash", "retrieved", "version", "id", "documentHash")
                    }
                )
                == r["hash"]
            )
            for url in [r["source"], r["link"]]:
                assert url.startswith("https://") and urlparse(url).hostname in hosts
            assert (
                safe(r["title"]) or r["kind"] in ("Bill", "Audit")
            ) and not re.search(r"[\w.-]+@[\w.-]+\.\w+", r["text"])
        path = f"{r['place']}/{(r['date'] or 'undated')[:4] if r['date'] else 'undated'}/{r['kind'].replace(' ','-')}.json"
        if r["kind"] == "Vote":
            path = path[:-5] + "-" + r["date"][5:7] + ".json"
        if r["kind"] == "Bill version":
            path = path[:-5] + "-" + r["group"] + ".json"
        chunks[path][id] = versions
        meta = {
            k: v
            for k, v in r.items()
            if k
            in "id title place date body kind amount year stage group member position speaker version outcome authors legId authorIds sequence excerpt restricted topic refs".split()
        }
        if r["kind"] == "Official" and r["place"] in directories:
            directory = directories[r["place"]]
            for item in directory["items"]:
                if item["name"] == r["title"]:
                    meta["term"] = dict(item, url=directory["url"])
        meta["changed"] = (
            len(versions) > 1
            and versions[-2]["text"] != r["text"]
            and versions[-2]["documentHash"] != r["documentHash"]
        )
        if "votes" in r:
            names = tuple(sorted(r["votes"]))
            meta["roster"] = rosters.setdefault(names, len(rosters))
            meta["snippet"] = (
                (
                    r.get("event", "") + " · "
                    if "overridden" in r.get("event", "")
                    else ""
                )
                + r["text"][:95]
                + ("…" if len(r["text"]) > 95 else "")
            )
        db.execute(
            "insert into records values(?,?,?)",
            (
                id,
                path,
                json.dumps(
                    dict(
                        meta,
                        path=path,
                        sourceId=sources.setdefault(r["source"], len(sources)),
                    )
                ),
            ),
        )
    assert chunks
    for path, chunk in chunks.items():
        save(out / path, chunk)
    index = [
        json.loads(x[0])
        for x in db.execute(
            "select metadata from records order by json_extract(metadata,'$.date') desc,id"
        )
    ]
    save(
        out / "index.json",
        dict(
            records=index,
            sources=list(sources),
            rosters=list(rosters),
            places=places,
            updated=max(x["attempt"] for x in health.values()),
        ),
    )
    from evidence import evidence

    report, queue = evidence(history, read(Path("reviews.json"), []))
    save(out / "directories.json", directories)
    save(out / "evidence.json", report)
    save(Path(".cache/review-queue.json"), queue)
    save(out / "health.json", list(health.values()))
    for p in places:
        rows = [x for x in index if x["place"] == p]
        from collections import Counter

        print(p, len(rows), Counter(r["kind"] for r in rows))
    assert sum(f.stat().st_size for f in out.rglob("*.json")) < 780000000


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", choices=places)
    parser.add_argument("--year", type=int)
    for flag in ("local", "refresh", "export", "archive"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()
    start = date(args.year, 1, 1) if args.year else today - timedelta(days=364)
    end = date(args.year, 12, 31) if args.year else today + timedelta(days=90)
    history = read(root / "history.json", {})
    health = read(root / "health.json", {})
    for key in list(health):
        if health[key]["label"] == "Recorded votes":
            health[key].update(status="Replaced by monthly exports", failed=0)
    if args.local:
        Path(".cache").mkdir(exist_ok=True)
    if not args.export:
        collect()
    export()
    if not args.export:
        save(root / "history.json", history)
        save(root / "health.json", health)
