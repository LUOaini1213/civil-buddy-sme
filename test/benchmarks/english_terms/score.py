#!/usr/bin/env python3
"""Scores the English tender terms against an answer key. The rules are in DEFINITIONS.md, fixed before anything was scored.

    python test/benchmarks/english_terms/score.py --key KEY.json --files FOLDER          development files, as often as wanted
    python test/benchmarks/english_terms/score.py --key KEY.json --files FOLDER --final --commit HASH [--sha256 SHA256.txt]

Without --final only the files listed in known_files.json are scored (the build files and the made-up tenders): a file this
list does not know is a file nobody may look at twice, so it is scored with --final or not at all.

--final scores sealed files ONCE. Before it starts it checks that the working tree is clean and stands at the named commit, that
every file has the sha256 of the key (and of the seal list, when given), that the key holds all 13 terms, and that these files have
not been scored before. Then it writes down that the run has begun - in final_run.json beside this script and in the git folder,
where a reset or a clean does not reach it - and only then reads the first file. A run that breaks off has been used up too.
The headline is the reader's default setting; with a local model at hand the other setting is scored second, in the same run.

This file compares values with its own code and shares none with the reader.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TERMS = ("closing", "submission", "period", "validity", "tender_deposit", "performance_security", "liquidated_damages",
         "defects_liability", "insurance", "payment", "award_criteria", "briefing", "conditions")
GRADES = ("right", "partly right", "wrong", 'right "not found"', 'wrong "not found"')
LEDGER = "final_run.json"


# --- comparing a piece of the key with a shown value -------------------------------------------------------------------

_MONTHS = {m: i for i, names in enumerate(("jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july",
                                           "aug august", "sep sept september", "oct october", "nov november", "dec december"), 1)
           for m in names.split()}
_MONTH = r"(" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?"
_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                    "seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD = "|".join(sorted([*_ONES, *_TENS], key=len, reverse=True))
_NUMBER_WORD = rf"(?:(?:{'|'.join(_TENS)})[- ]?(?:{'|'.join(w for w, i in _ONES.items() if 0 < i < 10)})|{_WORD})"


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    for a, b in (("Ɵ", "ti"), ("Ʃ", "tt"), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("\u00ad", "")):
        text = text.replace(a, b)
    return text.lower()


def _digits(text: str) -> str:
    """Number words as digits: "thirty (30) days" and "four years" -> "30 (30) days", "4 years"."""
    def value(m: "re.Match[str]") -> str:
        parts = re.findall(_WORD, m.group(0))
        return str(sum(_TENS.get(p, _ONES.get(p, 0)) for p in parts))
    return re.sub(rf"\b{_NUMBER_WORD}\b", value, text)


def dates(text: str) -> Set[str]:
    text, found = _fold(text), set()
    def add(y: str, m: int, d: str) -> None:
        try:
            found.add(datetime.date(int(y), m, int(d)).isoformat())
        except ValueError:
            pass
    for m in re.finditer(rf"(\d{{1,2}})\s*(?:st|nd|rd|th)?\s*(?:day of\s*)?{_MONTH}\s*,?\s*(\d{{4}})", text):
        add(m.group(3), _MONTHS[m.group(2)], m.group(1))
    for m in re.finditer(rf"{_MONTH}\s*(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(\d{{4}})", text):
        add(m.group(3), _MONTHS[m.group(1)], m.group(2))
    for m in re.finditer(r"(?<!\d)(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})(?!\d)", text):   # 08/05/2026: read both ways
        add(m.group(3), int(m.group(2)), m.group(1))
        add(m.group(3), int(m.group(1)), m.group(2))
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        add(m.group(1), int(m.group(2)), m.group(3))
    return found


def times(text: str) -> Set[str]:
    text, found = _fold(text), set()
    for m in re.finditer(r"(?<![\d.:])(\d{1,2})\s*(?:[:.]\s*(\d{2}))?\s*([ap])\.?\s?m\b", text):
        hour = int(m.group(1)) % 12 + (12 if m.group(3) == "p" else 0)
        found.add(f"{hour:02d}:{int(m.group(2) or 0):02d}")
    if re.search(r"\bnoon\b", text):
        found.add("12:00")
    for m in re.finditer(r"(?<![\d.:])([01]?\d|2[0-3])[:.]?([0-5]\d)\s*(?:hrs?|hours?)\b", text):
        found.add(f"{int(m.group(1)):02d}:{m.group(2)}")
    for m in re.finditer(r"(?<![\d.:])([01]?\d|2[0-3]):([0-5]\d)(?!\d)(?!\s*(?:[ap]\.?\s?m|noon))", text):
        found.add(f"{int(m.group(1)):02d}:{m.group(2)}")
    return found


def percents(text: str) -> Set[float]:
    return {float(m.group(1)) for m in re.finditer(r"(\d+(?:\.\d+)?)\s*\)?\s*(?:%|per\s?cent\b)", _digits(_fold(text)))}


def lengths(text: str) -> Set[Tuple[str, float]]:
    """Lengths of time: {("day", 180)}; years as months, weeks as days. Calendar, working, consecutive days are all days."""
    found = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:\(\s*(\d+(?:\.\d+)?)\s*\))?\s*\)?\s*-?\s*(?:(?:calendar|working|consecutive|business|clear)\s*)*"
                         r"(day|week|month|year)s?\b", _digits(_fold(text))):
        n, unit = float(m.group(2) or m.group(1)), m.group(3)       # "one hundred twenty (120) days": the figure in brackets
        found.add(("month", n * 12) if unit == "year" else ("day", n * 7) if unit == "week" else (unit, n))
    return found


def amounts(text: str) -> Set[float]:
    found = set()
    for m in re.finditer(r"(?:[$£€₹]|\brs\.?|\binr|\bsgd|\busd|\bhkd|\bphp|\brm)\s*(\d[\d,]*(?:\.\d+)?)\s*(million|m\b)?", _fold(text)):
        found.add(float(m.group(1).replace(",", "").rstrip(".")) * (1e6 if m.group(2) else 1))
    return found


def words(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", _fold(text))


def _weak(piece: str) -> bool:
    """A bare number or a time unit says nothing alone: "$100 per occasion" does not hit ["$640", "per day"]."""
    return bool(re.fullmatch(r"(?:(?:per|each|every)?\s*(?:day|week|month|year|calendar day)|monthly|\d+)", _fold(piece).strip()))


def _one(piece: str, text: str) -> bool:
    piece = piece.strip()
    if re.fullmatch(r"\d+", piece):
        return bool(re.search(rf"(?<![\d.,]){piece}(?!\d|[.,]\d)", _fold(text)))
    for read in (dates, percents, lengths, amounts, times):
        wanted = read(piece)
        if wanted and not re.sub(r"[^a-z]+", "", re.sub(r"(?:us|hk|s|rs|per|percent|cent|noon|hrs|hours|days?|weeks?|months?|years?|calendar|[ap]\.?m\.?|"
                                                        + "|".join(_MONTHS) + r")(?![a-z])", "", _fold(piece))):
            return bool(wanted & read(text))
    return words(piece) in words(text)


def piece_in(piece: str, text: str) -> bool:
    return any(_one(alternative, text) for alternative in piece.split("|"))


# --- one term of one file ----------------------------------------------------------------------------------------------

#: the terms whose one value has pieces that may be shown one by one: the criteria, the kinds of insurance
SPREAD = ("award_criteria", "insurance")


def grade(term: str, entry: Dict[str, Any], shown: List[Dict[str, Any]]) -> Tuple[str, str]:
    """(grade, why) for the values shown for a term: [{"value": "...", "pages": [3]}] (pages empty: the file stores none).

    The FIRST piece of a value in the key is its main piece: the date of a closing time, the rate of the damages. A shown value
    that lacks the main piece of every value in the key is not in the key, however many other pieces it shares ("2 March, 3pm"
    is not "9 March, 3pm")."""
    if entry.get("absent"):
        return ('right "not found"', "") if not shown else ("wrong", "shown for a term the document does not state")
    if not shown:
        return 'wrong "not found"', ""
    required, optional = entry.get("required") or [], entry.get("optional") or []
    spread = term in SPREAD

    def pieces(value: Dict[str, Any], held: Dict[str, Any]) -> List[str]:
        return [p for p in value["has"] if piece_in(p, held["value"])]

    def named(value: Dict[str, Any], held: Dict[str, Any]) -> bool:
        if spread:
            return any(not all(_weak(a) for a in p.split("|")) for p in pieces(value, held))
        return piece_in(value["has"][0], held["value"])

    def whole(value: Dict[str, Any], held: Dict[str, Any]) -> bool:
        return len(pieces(value, held)) == len(value["has"])

    def on_page(value: Dict[str, Any], held: Dict[str, Any]) -> bool:
        return not held.get("pages") or bool(set(held["pages"]) & set(value["pages"]))

    why: List[str] = []
    for value in required:
        complete = [held for held in shown if whole(value, held)]
        if not complete and spread:
            some = [held for held in shown if named(value, held)]
            if {p for held in some for p in pieces(value, held)} == set(value["has"]):
                complete = some
        if not complete:
            got = max((pieces(value, held) for held in shown), key=len)
            why.append("missing " + ", ".join(p for p in value["has"] if p not in got))
        elif not any(on_page(value, held) for held in complete):
            why.append(f"page {complete[0].get('pages')}, the key says {value['pages']}")
    values = required + optional
    for held in shown:
        if any(whole(v, held) for v in values):
            continue
        near = [v for v in values if named(v, held)]
        # an unfinished showing of a value: already counted as missing a piece - unless the same value is shown whole beside it,
        # then this one says something else ("10% per month" beside "10% per week"); a date without its time says nothing else
        if near and (spread or any(not any(whole(v, other) for other in shown) or dates(v["has"][0]) for v in near)):
            continue
        why.append(f"not in the key: {held['value'][:60]!r}")
    if not any(named(v, held) for v in values for held in shown):
        return "wrong", "; ".join(why)
    return ("partly right", "; ".join(why)) if why else ("right", "")


def check_key(key: Dict[str, Any]) -> List[str]:
    problems = []
    for item in key.get("files") or [{}]:
        name = item.get("id") or item.get("file") or "?"
        terms = item.get("terms") or {}
        for term in TERMS:
            entry = terms.get(term)
            if not isinstance(entry, dict) or bool(entry.get("absent")) == bool(entry.get("required")):
                problems.append(f"{name}: {term}: give either required values or absent")
                continue
            for value in (entry.get("required") or []) + (entry.get("optional") or []):
                if not value.get("has") or not value.get("pages"):
                    problems.append(f"{name}: {term}: a value needs has and pages")
        problems += [f"{name}: unknown term {term}" for term in terms if term not in TERMS]
        if not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256") or "")):
            problems.append(f"{name}: no sha256")
    return problems


# --- running the reader ------------------------------------------------------------------------------------------------

def read_with(setting: str) -> Callable[[Path], Dict[str, Any]]:
    sys.path.insert(0, str(ROOT))
    from packing_assistant.tools import english_terms

    return lambda path: english_terms.read_file(path, model=setting)


def run(key: Dict[str, Any], folder: Path, reader: Callable[[Path], Dict[str, Any]], verbose: bool = False, final: bool = False) -> Dict[str, Any]:
    total = {g: 0 for g in GRADES}
    files = []
    for item in key["files"]:
        started = time.monotonic()
        try:
            result = reader(folder / item["file"])
        except Exception as exc:    # noqa: BLE001 - in the final run a file the reader fails on has thirteen terms "not found"; that is its grade
            if not final:
                raise
            result = {"mode": f"not read: {type(exc).__name__}: {str(exc)[:80]}", "terms": {}}
        seconds = round(time.monotonic() - started, 1)
        grades = {}
        for term in TERMS:
            shown = (result["terms"].get(term) or {}).get("values") or []
            if result.get("unit") == "paragraph":               # the file stores no pages: nothing to compare (DEFINITIONS.md, 1)
                shown = [{**held, "pages": []} for held in shown]
            verdict, why = grade(term, item["terms"][term], shown)
            grades[term] = verdict
            total[verdict] += 1
            if verbose and why or verbose and verdict == 'wrong "not found"':
                print(f"  {item['id']:4} {term:21} {verdict:18} {why}")
        counts = {g: sum(1 for v in grades.values() if v == g) for g in GRADES}
        files.append({"id": item["id"], "seconds": seconds, "counts": counts, "grades": grades, "mode": result.get("mode")})
        print(f"{item['id']:14}" + "  ".join(f"{g} {counts[g]}" for g in GRADES) + f"  | {seconds} s  | {result.get('mode')}")
    print(f"{'all':14}" + "  ".join(f"{g} {total[g]}" for g in GRADES) + f"  | {sum(total.values())} terms")
    return {"total": total, "terms": sum(total.values()), "files": files}


# --- the final run -----------------------------------------------------------------------------------------------------

def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", check=True, timeout=60).stdout.strip()


def ledgers(root: Path, here: Path) -> List[Path]:
    common = Path(_git(root, "rev-parse", "--git-common-dir"))
    return [here / LEDGER, (common if common.is_absolute() else root / common) / "english-terms-final-run.json"]


def seal_list(text: str) -> Set[str]:
    return set(re.findall(r"\b[0-9a-f]{64}\b", text.lower()))


def refuse_reasons(key: Dict[str, Any], folder: Path, commit: str, seal: Optional[str], root: Path, here: Path) -> List[str]:
    """Why a final run may not start. Reads the files only to hash them."""
    reasons = check_key(key)
    head = _git(root, "rev-parse", "HEAD")
    if len(commit) < 7 or not head.startswith(commit.lower()):
        reasons.append(f"HEAD is {head[:10]}, not the named commit {commit or '(none)'}")
    if _git(root, "status", "--porcelain", "--untracked-files=all"):
        reasons.append("the working tree is not clean")
    known = {f["sha256"] for f in json.loads((here / "known_files.json").read_text(encoding="utf-8"))["files"]}
    wanted = set()
    for item in key.get("files") or []:
        path = folder / str(item.get("file"))
        if not path.is_file():
            reasons.append(f"{item.get('id')}: no such file")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        wanted.add(digest)
        if digest != item.get("sha256"):
            reasons.append(f"{item.get('id')}: the file is not the one the key was written for (sha256 differs)")
        if seal is not None and digest not in seal_list(seal):
            reasons.append(f"{item.get('id')}: the file is not on the seal list")
        if digest in known:
            reasons.append(f"{item.get('id')}: a development file cannot be a final file")
    for ledger in ledgers(root, here):
        if ledger.is_file():
            done = json.loads(ledger.read_text(encoding="utf-8"))
            if wanted & set(done.get("sha256") or []):
                reasons.append(f"these files were scored once already, on {done.get('begun')} at commit {str(done.get('commit'))[:10]} ({ledger.name})")
    return reasons


def final_run(key: Dict[str, Any], folder: Path, commit: str, seal: Optional[str], settings: Callable[[], List[Tuple[str, Callable[[Path], Dict[str, Any]]]]],
              root: Path = ROOT, here: Path = HERE) -> Tuple[int, Dict[str, Any]]:
    reasons = refuse_reasons(key, folder, commit, seal, root, here)
    if reasons:
        for line in reasons:
            print("REFUSED: " + line)
        return 2, {}
    record: Dict[str, Any] = {"set": key.get("set"), "commit": _git(root, "rev-parse", "HEAD"), "begun": datetime.datetime.now().isoformat(timespec="seconds"),
                              "finished": None, "sha256": [f["sha256"] for f in key["files"]],
                              "key_sha256": hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
                              "files": [{k: f.get(k) for k in ("id", "owner", "link", "pages", "sha256") if f.get(k)} for f in key["files"]], "runs": []}

    def save() -> None:
        for ledger in ledgers(root, here):
            ledger.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    save()                                                      # used up from here on, whatever happens next
    for name, reader in settings():
        print(f"== {name}")
        record["runs"].append({"setting": name, **run(key, folder, reader, verbose=True, final=True)})
        save()
    record["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    save()
    return 0, record


def _settings() -> List[Tuple[str, Callable[[Path], Dict[str, Any]]]]:
    """The default first; then the other setting, when a local model answers."""
    sys.path.insert(0, str(ROOT))
    from packing_assistant.tools import english_terms

    default = english_terms.DEFAULT_MODEL_SETTING
    other = "off" if default != "off" else "on"
    out = [(f"default (model {default})", read_with(default))]
    if other == "off" or english_terms.model_ready():
        out.append((f"second, for comparison (model {other})", read_with(other)))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--files", type=Path, required=True)
    parser.add_argument("--model", default="", help="off | on | the name of a local model (default: the reader's default setting)")
    parser.add_argument("--json", type=Path)
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--commit", default="")
    parser.add_argument("--sha256", type=Path)
    args = parser.parse_args(argv)
    key = json.loads(args.key.read_text(encoding="utf-8"))
    if args.final:
        if args.model:
            parser.error("--final runs the default setting; --model cannot be chosen")
        code, _record = final_run(key, args.files, args.commit, args.sha256.read_text(encoding="utf-8", errors="replace") if args.sha256 else None, _settings)
        return code
    problems = check_key(key)
    known = {f["sha256"] for f in json.loads((HERE / "known_files.json").read_text(encoding="utf-8"))["files"]}
    for item in key["files"]:
        path = args.files / item["file"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
        if digest != item["sha256"]:
            problems.append(f"{item['id']}: missing, or not the file the key was written for")
        elif digest not in known:
            problems.append(f"{item['id']}: not a development file; use --final, once")
    if problems:
        for line in problems:
            print("REFUSED: " + line)
        return 2
    sys.path.insert(0, str(ROOT))
    from packing_assistant.tools import english_terms

    result = run(key, args.files, read_with(args.model or english_terms.DEFAULT_MODEL_SETTING), args.verbose)
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
