from collect import *
from concurrent.futures import ThreadPoolExecutor
import sys

groups = defaultdict(set)
for v in read(root / "history.json", {}).values():
    r = v[-1]
    if "--sample" in sys.argv and groups[urlparse(r["link"]).hostname]:
        continue
    groups[urlparse(r["link"]).hostname].add(r["link"].split("#")[0])


def verify(urls):
    failures = []
    for u in sorted(urls):
        try:
            res = fetch(u)
            if not res.content or "captcha" in str(res.content[:500]).lower():
                raise ValueError("unavailable")
        except Exception as e:
            print(u, str(e)[:80], flush=True)
            failures.append(u)
    return failures


with ThreadPoolExecutor(5) as pool:
    failed = sum(pool.map(verify, groups.values()), [])
    print(sum(map(len, groups.values())), "links tested, failures", len(failed))
    if failed:
        sys.exit(1)
