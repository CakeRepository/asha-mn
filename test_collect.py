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
            key = r["date"], r["body"], r["group"], r["text"]
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertTrue(r["votes"])
            self.assertNotIn("Ambiguous", r["votes"].values())
