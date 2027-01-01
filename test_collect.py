import unittest
from unittest.mock import patch
from types import SimpleNamespace
import collect as c
import json, re
from decimal import Decimal

history = c.read(c.root / "history.json", {})
rows = [v[-1] for v in history.values()]


class Records(unittest.TestCase):
    def test_rolling_window(self):
        self.assertEqual(set(c.places), {r["place"] for r in rows})
        for r in rows:
            if r["date"]:
                c.date.fromisoformat(r["date"])
            self.assertTrue(c.urlparse(r["source"]).hostname in c.hosts)
            self.assertEqual(len(r["documentHash"]), 64)

    def test_real_csv_totals(self):
        a = [r for r in rows if r.get("stage") == "Authorized"]
        self.assertTrue(a)
        self.assertEqual(
            sum(r["amount"] for r in a),
            sum(
                int(
                    Decimal(
                        re.search(r"\$([\d,]+(?:\.\d{2})?)", r["text"])[1].replace(
                            ",", ""
                        )
                    )
                    * 100
                )
                for r in a
            ),
        )
        self.assertEqual(len(a), len(set(r["section"] for r in a)))

    def test_pdf(self):
        for r in rows:
            if r["kind"] == "Department":
                self.assertEqual(
                    r["amount"],
                    c.cents(r["text"].splitlines()[-(2027 - int(r["year"]))]),
                )

    def test_export(self):
        index = c.read(c.out / "index.json", {})["records"]
        self.assertEqual(len(index), len(rows))
        self.assertEqual(set(history), {r["id"] for r in index})
        chunks = {k: c.read(c.out / k, {}) for k in {r["path"] for r in index}}
        for r in index:
            self.assertEqual(chunks[r["path"]][r["id"]], history[r["id"]])

    def test_no_duplicate(self):
        for v in history.values():
            self.assertFalse(c.merge(v.copy(), v[-1].copy()))

    def test_failed_sync(self):
        with patch.multiple(
            c,
            create=True,
            args=SimpleNamespace(city=None, refresh=True, local=False),
            history=history.copy(),
            health={},
        ), patch.object(c, "fetch", side_effect=c.requests.Timeout):
            snapshot = c.digest(c.history)
            c.sync(c.M, "Adopted budget", c.budget, c.finances)
            self.assertEqual(snapshot, c.digest(c.history))
            self.assertEqual(next(iter(c.health.values()))["failed"], 1)

    def test_real_files(self):
        if not c.Path(".cache/budget.pdf").exists():
            self.skipTest("downloaded originals only")
        for num, parser in [
            ("budget.pdf", c.finances),
            ("19", c.burn),
            ("18", c.shakopee),
            ("22", c.savage),
            ("13", c.laws),
            ("30", c.actions),
        ]:
            with patch.multiple(
                c, create=True, start=c.date(2026, 1, 1), end=c.date(2027, 3, 1)
            ):
                self.assertGreater(
                    len(list(parser(c.Path(".cache/" + num).read_bytes(), c.budget))), 0
                )

    def test_levy_originals(self):
        for url, expect in zip(
            c.levies, c.read(c.Path("archive-permissions.json"), []), strict=True
        ):
            file = c.Path("archive") / (expect + ".pdf")
            if not file.exists():
                self.skipTest(
                    "Get records-2026-12-31 release to run archive integration tests"
                )
            raw = file.read_bytes()
            self.assertEqual(c.sha(raw), expect)
            row = next(c.levy(raw, url))
            self.assertTrue(
                any(
                    r["documentHash"] == expect and r["amount"] == row["amount"]
                    for v in history.values()
                    for r in v
                )
            )

    def test_comparison(self):
        from evidence import evidence

        report, _ = evidence(history, [])
        for diff in report["comparisons"]:
            _, a, b = [history[k][-1] for k in diff["ids"]]
            self.assertEqual(
                diff["growth"], format((b["amount"] / a["amount"] - 1) * 100, ".2f")
            )
            self.assertNotEqual(a["documentHash"], b["documentHash"])

    def test_vote_identity(self):
        seen = set()
        for r in rows:
            if r["kind"] != "Vote":
                continue
            key = (
                r["place"],
                r["date"],
                r["body"],
                r["group"],
                r.get("motionHash", r["text"]),
            )
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertTrue(r["votes"])
            self.assertNotIn("Ambiguous", r["votes"].values())

    def test_denial_preserves_records(self):
        response = c.requests.Response()
        response.status_code = 403
        with patch.multiple(
            c,
            create=True,
            args=SimpleNamespace(city=None, refresh=True, local=False),
            history=history.copy(),
            health={},
            denied=set(),
        ), patch.object(
            c, "fetch", side_effect=c.requests.HTTPError(response=response)
        ) as get:
            original = c.digest(c.history)
            for url in c.levies:
                c.sync(c.M, "Certified levy", url, c.levy)
            self.assertEqual(get.call_count, 1)
            self.assertEqual(sum(h["failed"] for h in c.health.values()), 1)
            self.assertEqual(original, c.digest(c.history))
            self.assertTrue(all("403" in h["status"] for h in c.health.values()))

    def test_monthly_votes(self):
        votes = [
            r
            for r in rows
            if r["kind"] == "Vote"
            and r["place"] == c.M
            and r["date"].startswith("2026-")
        ]
        self.assertEqual(len({r["date"][:7] for r in votes}), 12)
        self.assertGreaterEqual(len(votes), 3025)
        for r in votes:
            self.assertEqual(len(r["votes"]), 13)
            self.assertEqual(r["date"][:7], c.url_month(r["source"]))
            self.assertGreater(r["csvRow"], 1)

    def test_spending(self):
        from evidence import evidence

        comparisons = evidence(history, [])[0]["spending"]
        self.assertTrue(comparisons)
        for diff in comparisons:
            a, b = [history[i][-1] for i in diff["ids"]]
            self.assertEqual(diff["delta"], b["amount"] - a["amount"])
            totals = [
                int(x.replace(",", "")) * 100000
                for x in re.findall(r"\d{1,3}(?:,\d{3})+", a["text"].splitlines()[-1])
            ]
            self.assertEqual(totals[-2:], [a["amount"], b["amount"]])
        for r in rows:
            if r["kind"] == "Campaign":
                self.assertGreater(r["entries"], 0)
                self.assertEqual(r["stage"], "Campaign expenditure")
            if r["kind"] == "Award":
                self.assertEqual(
                    r["amount"],
                    int(
                        Decimal(
                            re.search(r"\$([\d,]+(?:\.\d+)?)", r["text"])[1].replace(
                                ",", ""
                            )
                        )
                        * 100
                    ),
                )

    def test_bulletins(self):
        refs = [r for r in rows if r["kind"] == "File references"]
        self.assertTrue(refs)
        for r in refs:
            parent = history[r["group"]][-1]
            self.assertEqual(parent["kind"], "Council bulletin")
            self.assertEqual(parent["date"], r["date"])
            self.assertEqual(parent["link"], r["source"])
            self.assertEqual(sorted(set(r["refs"])), r["refs"])
            self.assertTrue(all(re.fullmatch(r"\d{4}-\d{5}", x) for x in r["refs"]))
        with self.assertRaises(ValueError):
            list(c.bulletin_list(b"", c.bulletin_feed))
