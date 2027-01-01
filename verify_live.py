import requests, hashlib, json, concurrent.futures, collections, sys

base = "https://cakerepository.github.io/asha-mn/"


def get(path):
    r = requests.get(base + path, timeout=20)
    r.raise_for_status()
    return r


index = get("data/index.json").json()
expected = json.load(open("data/history.json", encoding="utf8"))
records = index["records"]
paths = set(r["path"] for r in records)


def verify(path):
    res = get("data/" + path)
    return res.json(), len(res.content)


live = {}
size = 0
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for part, n in pool.map(verify, paths):
        size += n
        assert not set(live) & set(part)
        live.update(part)
assert len(records) == len(live)
print(
    "Published at",
    index["updated"],
    len(records),
    "rows",
    len(paths),
    "partitions",
    size,
    "bytes",
)
print(collections.Counter(x["place"] for x in records))
print(
    "Match",
    sum(live[k] == v for k, v in expected.items() if k in live),
    "/",
    len(expected),
)
for r in records:
    doc = live[r["id"]][-1]
    assert all(
        r[key] == doc[key] for key in ["title", "kind", "place", "date", "version"]
    )
    assert doc["source"].startswith("https://") and doc["link"].startswith("https://")
    assert len(doc["documentHash"]) == 64
print("Verified all details, sources, titles, dates and versions.")
report = get("data/evidence.json").json()
for c in report["comparisons"]:
    a, b = [live[x][-1] for x in c["ids"][1:]]
    print(c["proposed"], c["growth"], a["amount"] / 100, b["amount"] / 100)
sources = get("data/health.json").json()
print("Feeds", len(sources), collections.Counter(r["status"] for r in sources))
print([r["label"] for r in sources if r["failed"]])
print("Contracts", sum(r["amount"] for r in records if r["kind"] == "Contract") / 100)
if "--strict" in sys.argv:
    assert expected == live
