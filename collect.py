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


hosts = {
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
    if len(text) > 80 and len(text) < 40000 and safe(text):
        yield record(
            "Bill version",
            clean(b.title).split(" - ")[0],
            None,
            "Minnesota Legislature",
            "Bill text",
            text,
            u,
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
        if re.fullmatch("Finding [0-9]+", clean(h)):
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


def votes(raw, u):
    groups = defaultdict(dict)
    eligible = {
        r["group"]
        for r in current()
        if r["kind"] in ["Contract", "Resolution", "Ordinance"]
    }
    for body, d, f, t, m, name, typ, v, result in list(rows(raw))[1:]:
        if (
            body != "City Council"
            or typ != "Roll Call"
            or f not in eligible
            or not safe(t + " " + m)
            or not inside(d)
        ):
            continue
        key = d, f, t, m, result
        if name in groups[key] and groups[key][name] != v:
            groups[key][name] = "Ambiguous"
        else:
            groups[key][name] = v
    pages = {}
    for (d, f, t, m, result), roll in groups.items():
        if "Ambiguous" not in roll.values():
            link = lims + "/file/" + f
            if f not in pages:
                try:
                    cache = Path(".cache") / sha(link.encode())
                    html = (
                        cache.read_bytes()
                        if args.local and cache.exists()
                        else fetch(link).content
                    )
                    if args.local and not cache.exists():
                        cache.write_bytes(html)
                    pages[f] = (soup(html).main, sha(html))
                except requests.RequestException:
                    pages[f] = (None, None)
            main, source_hash = pages[f]
            matches = []
            for table in main.select("dialog table") if main else []:
                if not table.caption or "City Council, " not in clean(table.caption):
                    continue
                if "Vote type Roll Call Vote result " + result not in clean(
                    table.find_parent("dialog")
                ):
                    continue
                if day(clean(table.caption).split("Council, ")[1], "%b %d, %Y") != d:
                    continue
                card = table.find_parent(attrs={"data-item-card": True})
                motion = (
                    clean(card.select_one("[data-item-head]").div)
                    if card
                    else clean(main.h1.find_next_sibling().div)
                )
                if motion != " ".join(m.split()):
                    continue
                pairs = [
                    (clean(tr.td).split()[-1], clean(tr.select("td")[1]))
                    for tr in table.select("tbody tr")
                ]
                if (
                    len(dict(pairs)) == len(pairs)
                    and roll.items() <= dict(pairs).items()
                ):
                    matches.append(
                        (
                            dict(pairs),
                            clean(table.find_parent("li")).split(" Agenda")[0][:110],
                        )
                    )
            evidence = {}
            if len(matches) == 1:
                roll, event = matches[0]
                evidence = dict(rollSourceHash=source_hash, event=event)
            previous = next(
                (
                    x
                    for x in current()
                    if x.get("group") == f
                    and x["kind"] == "Vote"
                    and x["text"] == m
                    and x["date"] == d
                ),
                None,
            )
            if previous and previous.get("rollSourceHash") and not evidence:
                raise ValueError("Could not reconfirm item roll call")
            yield record(
                "Vote",
                t,
                d,
                "City Council",
                f + " · " + digest(m)[:10],
                m,
                lims + "/file/" + f,
                group=f,
                votes=roll,
                outcome=result,
                **evidence,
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
        if method == "Rendered HTML":
            raw = parse.capture()
            stamp = now()
        elif args.local and cache.exists():
            raw = cache.read_bytes()
            stamp = datetime.fromtimestamp(
                cache.stat().st_mtime, timezone.utc
            ).isoformat(timespec="seconds")
        else:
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
            success=now(),
            status="Collected",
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
    for year in range(start.year, min(today.year, end.year) + 1):
        sync(
            M,
            "Recorded votes",
            f"{lims}/reports/vote-record?handler=Csv&sort=CommitteeName&fromDate={year}-01-01&toDate={year}-12-31",
            votes,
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
            x
            for x in current()
            if x.get("versions")
            and len(x["versions"]) > 1
            and x["group"].endswith(str(y))
        ]
        for x in pairs[:4]:
            for link in [x["versions"][-1], x["versions"][0]]:
                sync(MN, x["section"] + " text", link, amendment)


def export():
    import jsonschema

    validator = jsonschema.Draft202012Validator(
        json.loads(Path("schema.json").read_text())
    )
    db = sqlite3.connect(":memory:")
    db.execute("create table records(id text primary key, path text, metadata text)")
    chunks = defaultdict(dict)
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
        chunks[path][id] = versions
        meta = {
            k: v
            for k, v in r.items()
            if k
            in "id title place date body kind amount year stage group member position speaker version outcome authors legId authorIds".split()
        }
        meta["changed"] = (
            len(versions) > 1
            and versions[-2]["text"] != r["text"]
            and versions[-2]["documentHash"] != r["documentHash"]
        )
        if "votes" in r:
            meta["members"] = list(r["votes"])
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
            (id, path, json.dumps(dict(meta, path=path, sourceKey=r["source"]))),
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
            places=places,
            updated=max(x["attempt"] for x in health.values()),
        ),
    )
    from evidence import evidence

    report, queue = evidence(history, read(Path("reviews.json"), []))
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
    if args.local:
        Path(".cache").mkdir(exist_ok=True)
    if not args.export:
        collect()
    export()
    if not args.export:
        save(root / "history.json", history)
        save(root / "health.json", health)
