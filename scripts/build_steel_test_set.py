#!/usr/bin/env python3
"""
生成钢结构合成测试集 test/excel/synthetic/*.xlsx（短件 / 超长 / 近限重 / 超重风险 / 长短混装）。

用法:
  python scripts/build_steel_test_set.py
  python scripts/build_steel_test_set.py --out output/steel_test_set
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MATERIAL_HEADERS = [
    "id",
    "name",
    "spec",
    "quantity",
    "weight_kg",
    "total_weight_kg",
    "length_mm",
    "width_mm",
    "height_mm",
    "part_no",
    "source_sheet",
    "note",
]


def write_xlsx(path: Path, headers: List[str], rows: List[Dict[str, Any]], sheet: str = "data") -> None:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E3A5F")
    for r in rows:
        ws.append([r.get(h, "") for h in headers])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)



def synthetic_cases() -> Dict[str, List[Dict[str, Any]]]:
    """
    2～5 套合成材料用例（列与材料标准一致）。
    """
    def M(i, name, q, w, L, W, H, note=""):
        return {
            "id": f"S{i:03d}",
            "name": name,
            "spec": f"{L}x{W}x{H}",
            "quantity": q,
            "weight_kg": w,
            "total_weight_kg": round(w * q, 2),
            "length_mm": L,
            "width_mm": W,
            "height_mm": H,
            "part_no": f"SYN-{i:03d}",
            "source_sheet": "synthetic",
            "note": note,
        }

    return {
        "syn_short_frames": [
            # 短件 → 偏 1.1/2 米框
            M(1, "镀锌短钢通", 40, 25, 900, 120, 120, "短件"),
            M(2, "连接板", 80, 8, 400, 300, 20, "板件"),
            M(3, "角码", 120, 2.5, 200, 150, 80, "小件"),
            M(4, "镀锌圆通短料", 30, 12, 1100, 80, 80, "短圆通"),
        ],
        "syn_long_6m": [
            # 大量超长
            M(1, "热镀锌空心铁通6m", 24, 48, 5800, 200, 200, "超长"),
            M(2, "幕墙支撑钢构件6m", 12, 95, 6000, 250, 180, "超长重"),
            M(3, "长杆件", 8, 60, 5500, 150, 150, "超长"),
        ],
        "syn_near_payload": [
            # 总重逼近 40HQ ~26t 有效载重
            M(1, "重型钢梁", 10, 1200, 4200, 350, 250, "近限重"),
            M(2, "重型钢柱", 8, 1100, 3800, 400, 400, "近限重"),
            M(3, "配重块钢件", 6, 900, 1500, 800, 600, "近限重"),
        ],
        "syn_overweight_risk": [
            # 故意超重/超尺 → 测风险
            M(1, "超重钢柱", 4, 8000, 4000, 500, 500, "单件极重"),
            M(2, "超长超宽件", 2, 3000, 12000, 2400, 1000, "超柜尺"),
            M(3, "普通连接件", 20, 15, 600, 400, 100, "正常对照"),
        ],
        "syn_mixed_realistic": [
            # 长短混装 + 大量小件
            M(1, "镀锌钢通", 60, 45, 2500, 250, 250, "中长"),
            M(2, "镀锌钢通长件", 20, 85, 4200, 250, 250, "4米级"),
            M(3, "幕墙支撑", 15, 70, 3800, 300, 200, "支撑"),
            M(4, "铁垫片", 500, 0.2, 150, 100, 10, "小件"),
            M(5, "短支撑", 40, 18, 800, 150, 150, "短件"),
        ],
    }


README = """# 钢结构测试集（合成 Excel）

`synthetic/` 下 5 份材料清单全部是合成数据，由 `scripts/build_steel_test_set.py` 生成，不含任何真实项目的料单。

列：`id | name | spec | quantity | weight_kg | total_weight_kg | length_mm | width_mm | height_mm | part_no | source_sheet | note`

| 文件 | 用途 |
|------|------|
| syn_short_frames.xlsx | 只有短件 |
| syn_long_6m.xlsx | 大量 4–6 米超长件 |
| syn_near_payload.xlsx | 总重接近 40HQ 限重 |
| syn_overweight_risk.xlsx | 故意超重 / 超尺，测风险合规 |
| syn_mixed_realistic.xlsx | 长短混装 |

```bash
python scripts/build_steel_test_set.py   # 重新生成
python scripts/run_excel_tests.py        # 用这些清单跑拼柜
```
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "test" / "excel"))
    args = ap.parse_args()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    syn_dir = out_dir / "synthetic"
    names = []
    for name, rows in synthetic_cases().items():
        write_xlsx(syn_dir / f"{name}.xlsx", MATERIAL_HEADERS, rows, "materials")
        names.append(f"{name}.xlsx")
        print(f"  synthetic/{name}.xlsx  n={len(rows)} net={sum(r['total_weight_kg'] for r in rows):.0f}kg")

    schema = {
        "description": "钢结构 材料→铁架→拼柜 测试 Excel 列定义（合成数据）",
        "material_columns": MATERIAL_HEADERS,
        "units": {"length": "mm", "weight": "kg"},
        "synthetic_cases": {
            "syn_short_frames": "只有短件，期望偏 1.1/2 米铁架",
            "syn_long_6m": "大量 4–6 米超长件",
            "syn_near_payload": "总重接近 40HQ 限重",
            "syn_overweight_risk": "故意超重/超尺，测风险合规",
            "syn_mixed_realistic": "长短混装",
        },
    }
    for fname, body in (
        ("SCHEMA.json", json.dumps(schema, ensure_ascii=False, indent=2) + "\n"),
        ("MANIFEST.json", json.dumps({"synthetic": sorted(names)}, ensure_ascii=False, indent=2) + "\n"),
        ("README.md", README),
    ):
        (out_dir / fname).write_text(body, encoding="utf-8", newline="\n")
    print(f"DONE → {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
