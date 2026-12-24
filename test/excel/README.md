# 钢结构测试集（合成 Excel）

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
