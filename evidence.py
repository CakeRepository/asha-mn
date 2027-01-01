"""Strict comparisons only. No conclusions about people."""

from collections import defaultdict
from itertools import combinations
from decimal import Decimal, ROUND_HALF_UP
import re

classes = [
    "Supported by available records",
    "Contradicted by available records",
    "Partially supported",
    "Missing context",
    "Insufficient evidence",
    "Superseded by later information",
    "Under review",
]


def evidence(history, reviewed):
    current = [v[-1] for v in history.values()]
    candidates = []
    groups = defaultdict(list)
    for r in current:
        if r.get("amount") is not None:
            groups[
                (
                    r["place"],
                    r["kind"],
                    r["year"],
                    r["body"],
                    r["title"],
                    r.get("group"),
                )
            ].append(r)
    for rows in groups.values():
        for a, b in combinations(rows, 2):
            if a["amount"] == b["amount"] or a["documentHash"] == b["documentHash"]:
                continue
            if a["stage"] == b["stage"] and a["date"] == b["date"]:
                reason = "Same scope and date, different amounts in cents"
            elif {a["stage"], b["stage"]} == {"Actual", "Adopted"}:
                reason = "Same fiscal year and department, plan and spending differ"
            elif {a["stage"], b["stage"]} == {"Proposed", "Adopted"}:
                reason = "Proposal and adopted amount differ"
            else:
                continue
            candidates.append(
                dict(
                    reason=reason,
                    ids=[a["id"], b["id"]],
                    differenceCents=b["amount"] - a["amount"],
                )
            )
    for v in history.values():
        if (
            len(v) > 1
            and v[-2]["text"] != v[-1]["text"]
            and v[-2]["documentHash"] != v[-1]["documentHash"]
        ):
            candidates.append(
                dict(
                    reason="Source and excerpt changed",
                    ids=[v[-1]["id"]],
                    versions=[len(v) - 1, len(v)],
                )
            )
    proposals = [
        r for r in current if r["kind"] == "Proposal" and r["group"] == "2026-00942"
    ]
    levy = sorted(
        [r for r in current if r["kind"] == "Levy" and r["place"] == "Minneapolis"],
        key=lambda r: r["year"],
    )
    result = []
    if proposals and [x["year"] for x in levy] == ["2026", "2027"]:
        p = proposals[0]
        m = re.search(r"([\d.]+) percent property tax levy increase", p["text"])
        if (
            m
            and levy[0]["amount"]
            and levy[0]["documentHash"] != levy[1]["documentHash"]
        ):
            change = (
                Decimal(100)
                * (levy[1]["amount"] - levy[0]["amount"])
                / levy[0]["amount"]
            )
            result.append(
                dict(
                    place=p["place"],
                    ids=[p["id"]] + [r["id"] for r in levy],
                    proposed=m[1],
                    growth=str(change.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)),
                )
            )
    for r in current:
        if result and r.get("reported") and r.get("group") == "2026-00942":
            result[0].update(reported=r["reported"], release=r["id"])
    spending = []
    for group in groups.values():
        stages = {r["stage"]: r for r in group if r["kind"] == "General Fund"}
        if {"Annual final budget", "Annual actual"} <= stages.keys():
            a, b = stages["Annual final budget"], stages["Annual actual"]
            if a["documentHash"] == b["documentHash"]:
                spending.append(
                    dict(ids=[a["id"], b["id"]], delta=b["amount"] - a["amount"])
                )
    for finding in reviewed:
        assert finding["status"] in classes and re.fullmatch(
            r"https://github.com/CakeRepository/asha-mn/pull/\d+", finding["review"]
        )
        assert (
            finding["statement"] in history
            and history[finding["statement"]][-1]["kind"] == "Statement"
        )
        assert finding["support"] or finding["conflicts"]
        for id in finding["support"] + finding["conflicts"] + finding["later"]:
            assert id in history and id != finding["statement"]
        assert (
            len(
                {
                    history[id][-1]["documentHash"]
                    for id in [finding["statement"]]
                    + finding["support"]
                    + finding["conflicts"]
                }
            )
            > 1
        )
    return dict(spending=spending, comparisons=result, reviewed=reviewed), candidates
