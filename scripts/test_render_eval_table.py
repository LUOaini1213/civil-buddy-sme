#!/usr/bin/env python3
"""The check on the quoted fan-out numbers must reject an altered document, not only accept the current one.

    python scripts/test_render_eval_table.py
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import render_eval_table as ev  # noqa: E402

QUOTING = [ROOT / "docs/eval/fanout16x8-2026-09-02/README.md", ROOT / "docs/civil-buddy/prd-pack-ship.md"]

# (text in the page, what it is changed to). README.md is English with one Chinese evidence row.
README_CHANGES = {
    "README.md": [
        ("only **71 of 128** produced", "only **91 of 128** produced"),
        ("`can_fit=True` in 71 of 128", "`can_fit=True` in 91 of 128"),
        ("64 of 64 on the 4-row sample", "60 of 64 on the 4-row sample"),
        ("7 of 64 on the 7-row one", "17 of 64 on the 7-row one"),
        ("The other 57 return", "The other 37 return"),
        ("84 runs ended in `need_revision`", "48 runs ended in `need_revision`"),
        ("27 of them with a plan that fits", "0 of them with a plan that fits"),
        ("Each run loads **one piece per cargo row**, not the listed quantities", "Each run loads the listed quantities"),
        ("2 to 7 crates", "2 to 37 crates"),
        ("64 distinct inputs", "128 distinct inputs"),
        ("**71/128**", "**128/128**"),
        ("其余 57 次", "其余 37 次"),
        ("**128/128 PASS**", "**127/128 PASS**"),
    ],
    "README.zh.md": [
        ("**64** 种不同输入", "**128** 种不同输入"),
        ("**71/128**", "**128/128**"),
        ("其余 57 次", "其余 37 次"),
        ("每行货只装 1 件，不是清单上的件数", "按清单上的件数装"),
        ("2–7 箱", "2–37 箱"),
        ("64/64 次装得下（4 行的样本）", "64/64 次装得下（7 行的样本）"),
        ("7/64 次装得下（7 行的样本）", "17/64 次装得下（7 行的样本）"),
        ("其中 27 次方案装得下", "其中 0 次方案装得下"),
        ("**128/128 PASS**", "**127/128 PASS**"),
    ],
}
QUOTING_CHANGES = [
    ("71/128", "81/128"),
    ("每行货只装 1 件，不是清单上的件数", "按清单上的件数装"),
    ("7/64 次装得下（7 行的样本）", "9/64 次装得下（7 行的样本）"),
    ("`need_revision` 84 次", "`need_revision` 48 次"),
]


def main() -> int:
    meta = json.loads(ev.DEFAULT_RUN.with_name("fetch_meta.json").read_text(encoding="utf-8"))
    for item in meta["items"]:  # the archive note says every path is relative to the repository
        assert not re.match(r"[A-Za-z]:|[\\/]", item["path"]) and (ROOT / item["path"]).is_file(), item["path"]

    s = ev.summary(ev.load())
    s.update(ev.diversity(ev.load(), ev.DEFAULT_RUN.with_name("fetch_meta.json")))
    assert s["pieces_per_row"] == [1], s["pieces_per_row"]
    assert sum(a for a, _ in s["fit_by_rows"].values()) == s["can_fit_true"], s["fit_by_rows"]

    with tempfile.TemporaryDirectory() as tmp:
        for name, changes in README_CHANGES.items():
            text = (ROOT / name).read_text(encoding="utf-8")
            assert ev.check_readme(ROOT / name, s) == [], name
            copy = Path(tmp) / name  # the page's language is read from its name
            for old, new in changes:
                assert old in text, f"not in {name}: {old}"
                copy.write_text(text.replace(old, new), encoding="utf-8")
                assert ev.check_readme(copy, s), f"{name} accepted: {old} -> {new}"
    for doc in QUOTING:
        body = doc.read_text(encoding="utf-8")
        assert ev.check_quotes(body, s, ("zh",)) == [], doc
        for old, new in QUOTING_CHANGES:
            plain = body.replace("*", "")
            assert old in plain, (doc.name, old)
            assert ev.check_quotes(plain.replace(old, new), s, ("zh",)), f"{doc.name} accepted: {old} -> {new}"
    print(f"RENDER EVAL TABLE PASS: {sum(map(len, README_CHANGES.values()))} altered README copies and "
          f"{len(QUOTING_CHANGES) * len(QUOTING)} altered copies of the other documents rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
