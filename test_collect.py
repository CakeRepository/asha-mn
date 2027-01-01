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
