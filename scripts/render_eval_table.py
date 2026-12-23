#!/usr/bin/env python3
"""Render the fan-out evaluation archive as a markdown table, or check that
the numbers README quotes are the numbers the archive contains.

    python scripts/render_eval_table.py                      # print the table
    python scripts/render_eval_table.py --check README.md    # exit 1 on any drift
    python scripts/render_eval_table.py --check-quotes FILE...   # other documents that quote the runs

The archive is docs/eval/<run>/rollup.json as written by
scripts/fanout16x8_online_cargo.py; every figure below is read from it, none
is typed in. No API key, no network.

Input diversity (how many source instances, lane variants and distinct inputs
the 128 runs really cover) is recomputed from the archived fetch_meta.json and
the committed cargo cache under data/external/, with the same functions the
evaluation used (load_material_bank, round_materials, round_options). So is the
split of the fitting runs by source sample. Every run loads one piece per cargo
row, not the listed quantities; each document that quotes the runs must say so. Distinct
outcomes are the distinct (boxes, can_fit, containers_used) triples in rollup.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "docs" / "eval" / "fanout16x8-2026-09-02" / "rollup.json"


def load(path: Path = DEFAULT_RUN) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _canon(materials: list) -> tuple:
    """A cargo list as a value: ids and names (which carry the lane number) are left out."""
    return tuple(sorted(
        (int(m.get("quantity") or m["qty"]), float(m["length_mm"]), float(m["width_mm"]), float(m["height_mm"]), float(m["weight_kg"]))
        for m in materials
    ))


def diversity(r: dict, fetch_meta_path: Path) -> dict:
    """Source instances, lane variants and distinct (materials, options) inputs behind the archived runs,
    plus the distinct outcomes the archive records."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import fanout16x8_online_cargo as fan

    meta = json.loads(fetch_meta_path.read_text(encoding="utf-8"))
    sources = {_canon(m) for m in fan.cargo_instances(meta)}
    lanes, rounds = int(r["lanes"]), int(r["rounds_per_lane"])
    bank = fan.load_material_bank(meta, n_lanes=lanes)
    inputs = {
        (_canon(fan.round_materials(bank[lane], rd)), json.dumps(fan.round_options(rd), sort_keys=True))
        for lane in range(lanes)
        for rd in range(1, rounds + 1)
    }
    outcomes = {
        (rd.get("n_boxes"), rd.get("can_fit"), rd.get("containers_used"))
        for lane in r.get("lanes_detail") or []
        for rd in lane.get("rounds", [])
    }
    # Which sample a lane got shows in its number of cargo rows (4 or 7): a variant keeps every row.
    fit_by_rows: dict[int, list[int]] = {}
    for lane in r.get("lanes_detail") or []:
        cell = fit_by_rows.setdefault(len(bank[int(lane["lane_id"])]), [0, 0])
        for rd in lane.get("rounds", []):
            cell[0] += rd.get("can_fit") is True
            cell[1] += 1
    return {
        "fit_by_rows": fit_by_rows,
        "pieces_per_row": sorted({int(m["quantity"]) for b in bank for m in b}),
        "source_instances": len(sources),
        "lane_variants": len({_canon(b) for b in bank}),
        "distinct_inputs": len(inputs),
        "distinct_outcomes": len(outcomes),
    }


def summary(r: dict) -> dict:
    lanes = r.get("lanes_detail") or []
    rounds = [rd for lane in lanes for rd in lane.get("rounds", [])]
    dts = sorted(float(rd["dt_s"]) for rd in rounds if rd.get("dt_s") is not None)
    phases: dict[str, int] = {}
    for rd in rounds:
        phases[str(rd.get("phase"))] = phases.get(str(rd.get("phase")), 0) + 1
    # PASS in this archive means the pipeline completed and returned a plan
    # (scripts/fanout16x8_online_cargo.py::_pass_criteria). Whether that plan
    # fits is a separate number, and the one a reader actually wants.
    can_fit_true = sum(1 for rd in rounds if rd.get("can_fit") is True)
    can_fit_false = sum(1 for rd in rounds if rd.get("can_fit") is False)
    return {
        "lanes": int(r["lanes"]),
        "rounds_per_lane": int(r["rounds_per_lane"]),
        "expected": int(r["total_runs_expected"]),
        "attempts": int(r["total_attempts"]),
        "pass": int(r["total_pass"]),
        "fail": int(r["total_fail"]),
        "all_green": bool(r["all_green"]),
        "records": len(rounds),
        "wall_s": float(r["wall_s"]),
        "workers": int(r.get("workers", 0)),
        "dt_median_s": dts[len(dts) // 2] if dts else None,
        "dt_max_s": dts[-1] if dts else None,
        "phases": phases,
        "can_fit_true": can_fit_true,
        "can_fit_false": can_fit_false,
        "need_revision": phases.get("need_revision", 0),
        "fit_need_revision": sum(1 for rd in rounds if rd.get("can_fit") is True and rd.get("phase") == "need_revision"),
        "boxes_range": (min(rd["n_boxes"] for rd in rounds), max(rd["n_boxes"] for rd in rounds)) if rounds else None,
        "finished_at": r.get("finished_at"),
        "entry": r.get("entry"),
    }


def table(s: dict) -> str:
    lines = [
        "| 指标 | 值 |",
        "|---|---|",
        f"| lanes × rounds | {s['lanes']} × {s['rounds_per_lane']} = {s['expected']} |",
        f"| attempts / pass / fail | {s['attempts']} / **{s['pass']}** / {s['fail']} |",
        f"| all_green | {s['all_green']} |",
        f"| per-run records in the archive | {s['records']} |",
        f"| wall time ({s['workers']} workers) | {s['wall_s']:.1f} s |",
        f"| per-run time, median / max | {s['dt_median_s']:.1f} s / {s['dt_max_s']:.1f} s |",
        f"| terminal phases | {', '.join(f'{k}: {v}' for k, v in sorted(s['phases'].items()))} |",
        f"| can_fit True / False (PASS = the pipeline completed, not that the cargo fits) | {s['can_fit_true']} / {s['can_fit_false']} |",
        f"| need_revision, of which can_fit is True | {s['need_revision']}, {s['fit_need_revision']} |",
    ]
    if "distinct_inputs" in s:
        lines += [
            f"| pieces loaded per cargo row (not the listed quantities) | {', '.join(map(str, s['pieces_per_row']))} |",
            *(f"| can_fit True on the {n}-row sample | {a} of {b} |" for n, (a, b) in sorted(s["fit_by_rows"].items())),
            f"| public source instances (D-Wave 3D-BPP samples that parse as cargo) | {s['source_instances']} |",
            f"| cargo variants derived from them (one per lane) | {s['lane_variants']} |",
            f"| distinct inputs among the {s['expected']} runs (materials + options) | {s['distinct_inputs']} |",
            f"| distinct outcomes (boxes, can_fit, containers_used) | {s['distinct_outcomes']} |",
        ]
    lines += [
        f"| entry | `{s['entry']}` |",
        f"| finished | {s['finished_at']} |",
    ]
    return "\n".join(lines)


# How a document states the runs: (language, pattern, the archive's values). Emphasis marks and line breaks
# are ignored. Every occurrence must match, and each language a document must cover has to state all of them.
def _statements(s: dict) -> list[tuple[str, str, tuple]]:
    (na, (a, ta)), (nb, (b, tb)) = sorted(s["fit_by_rows"].items())
    split, rest = (a, ta, na, b, tb, nb), (s["can_fit_false"],)
    revision = (s["need_revision"], s["fit_need_revision"])
    return [
        ("en", r"(\d+) of (\d+) on the (\d+)-row sample,? and (\d+) of (\d+) on the (\d+)-row (?:one|sample)", split),
        ("en", r"other (\d+) return `can_fit=False`", rest),
        ("en", r"loads (one) piece per cargo row, not the listed quantities", ("one",)),
        ("en", r"(\d+) runs ended in `need_revision`, (\d+) of them with a plan that fits", revision),
        ("if stated", r"(\d+) to (\d+) crates", s["boxes_range"]),
        ("zh", r"(\d+)/(\d+) 次装得下（(\d+) 行的样本）、(\d+)/(\d+) 次装得下（(\d+) 行的样本）", split),
        ("zh", r"其余 (\d+) 次 `can_fit=False`", rest),
        ("zh", r"每行货只装 (\d+) 件，不是清单上的件数", tuple(s["pieces_per_row"])),
        ("zh", r"`need_revision` (\d+) 次，其中 (\d+) 次方案装得下", revision),
        ("if stated", r"(\d+)–(\d+) 箱", s["boxes_range"]),
    ]


def check_quotes(text: str, s: dict, languages: tuple[str, ...]) -> list[str]:
    """Every "N of 128" / "N/128" is a figure the archive holds, and what the runs loaded and the split by
    sample are stated in each of `languages`."""
    text = re.sub(r"\s+", " ", text.replace("*", ""))
    problems = []
    known = {s["pass"], s["can_fit_true"]}
    for m in re.finditer(rf"(\d+) ?(?:/|of) ?{s['expected']}(?!\d)", text):
        if int(m.group(1)) not in known:
            problems.append(f"{m.group(0)!r} is quoted; the archive has {sorted(known)} of {s['expected']}")
    for lang, pattern, want in _statements(s):
        found = [tuple(int(x) if x.isdigit() else x for x in m.groups()) for m in re.finditer(pattern, text)]
        if not found and lang in languages:
            problems.append(f"({lang}) not stated: {pattern}; the archive gives {want}")
        problems += [f"({lang}) says {got}; the archive gives {want}: {pattern}" for got in found if got != want]
    return problems


def check_readme(readme: Path, s: dict) -> list[str]:
    text = readme.read_text(encoding="utf-8")
    # README.md is the English page (with the one Chinese evidence row), README.zh.md the Chinese one.
    language = "zh" if readme.name.endswith(".zh.md") else "en"
    problems = check_quotes(text, s, (language,)) if "fit_by_rows" in s else []
    # The evidence row: "**128** 次（16 并发 × 8 轮），2026-09-02 复跑 **128/128 PASS**"
    m = re.search(r"\*\*(\d+)\*\* 次（(\d+) 并发 × (\d+) 轮）.*?复跑 \*\*(\d+)/(\d+) PASS\*\*", text)
    if not m:
        problems.append("README evidence row for the fan-out evaluation not found")
    else:
        total, lanes, rounds, npass, nexp = (int(x) for x in m.groups())
        if (total, lanes, rounds) != (s["expected"], s["lanes"], s["rounds_per_lane"]):
            problems.append(f"README says {lanes}×{rounds}={total}; archive has {s['lanes']}×{s['rounds_per_lane']}={s['expected']}")
        if (npass, nexp) != (s["pass"], s["expected"]):
            problems.append(f"README says {npass}/{nexp} PASS; archive has {s['pass']}/{s['expected']}")
        if not s["all_green"] or s["attempts"] != s["expected"]:
            problems.append("archive is not all-green or attempts != expected")
    # The fit count must be quoted next to the PASS count, and must match.
    m2 = re.search(r"`can_fit=True` \*\*(\d+)/(\d+)\*\*", text)
    if not m2:
        problems.append("README does not state the can_fit=True count next to the PASS figure")
    else:
        fit, of = (int(x) for x in m2.groups())
        if (fit, of) != (s["can_fit_true"], s["expected"]):
            problems.append(f"README says can_fit=True {fit}/{of}; archive has {s['can_fit_true']}/{s['expected']}")
    if s["records"] != s["expected"]:
        problems.append(f"archive holds {s['records']} per-run records, expected {s['expected']}")
    # What the runs cover must be stated next to the run count, in the language of the page, and must match.
    if "distinct_inputs" in s:
        want = (s["source_instances"], s["lane_variants"], s["distinct_inputs"], s["distinct_outcomes"])
        m3 = re.search(
            r"\*\*(\d+)\*\* 个公开 D-Wave 3D-BPP 样本.*?\*\*(\d+)\*\* 个货物变体.*?\*\*(\d+)\*\* 种不同输入"
            r".*?\*\*(\d+)\*\* 种结果",
            text,
        )
        if not m3 and language == "zh":
            problems.append("README evidence row does not state sources / variants / distinct inputs / outcomes")
        elif m3 and tuple(int(x) for x in m3.groups()) != want:
            problems.append(f"README (zh) says sources/variants/inputs/outcomes {tuple(int(x) for x in m3.groups())}; "
                            f"archive gives {want}")
        m4 = re.search(
            r"(\d+) cargo variants of (\d+) public D-Wave 3D-BPP samples, (\d+) distinct inputs, "
            r"(\d+) distinct outcomes",
            text,
        )
        if not m4 and language == "en":
            problems.append("README English summary does not state variants / sources / distinct inputs / outcomes")
        elif m4:
            got = tuple(int(x) for x in m4.groups())
            if (got[1], got[0], got[2], got[3]) != want:
                problems.append(f"README (en) says variants/sources/inputs/outcomes {got}; archive gives "
                                f"{(want[1], want[0], want[2], want[3])}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", type=Path, default=DEFAULT_RUN, help="rollup.json of an archived run")
    ap.add_argument("--check", type=Path, metavar="README", help="verify the numbers quoted in this file")
    ap.add_argument("--check-quotes", type=Path, nargs="+", metavar="FILE", default=[],
                    help="verify the counts and the split by sample in Chinese documents that quote the runs")
    ap.add_argument("--fetch-meta", type=Path, default=None,
                    help="fetch_meta.json of the same run (default: next to --run)")
    args = ap.parse_args()
    r = load(args.run)
    s = summary(r)
    fetch_meta = args.fetch_meta or args.run.with_name("fetch_meta.json")
    if fetch_meta.is_file():
        s.update(diversity(r, fetch_meta))
    elif args.check or args.check_quotes:
        print(f"MISMATCH: {fetch_meta} not found; input diversity cannot be checked")
        return 1
    if args.check or args.check_quotes:
        bad = 0
        results = [(args.check, check_readme(args.check, s))] if args.check else []
        results += [(f, check_quotes(f.read_text(encoding="utf-8"), s, ("zh",))) for f in args.check_quotes]
        for path, problems in results:
            for p in problems:
                print("MISMATCH:", p)
            print(f"{path}: the fan-out numbers match {args.run.name}" if not problems else
                  f"{path}: {len(problems)} mismatch(es)")
            bad += len(problems)
        return 1 if bad else 0
    print(table(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
