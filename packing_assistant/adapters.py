"""API snake_case ↔ 内部工具中文键 适配。"""

from __future__ import annotations

from typing import Any, Dict, List


def material_quantity(m: Dict[str, Any]) -> int:
    """这一行引擎按几件算。`qty`、`quantity`、`数量` 同义，读原始行的地方都认这三个键。"""
    raw = m.get("quantity") or m.get("数量") or m.get("qty") or 1
    return int(float(raw)) if isinstance(raw, str) else int(raw)


def material_api_to_internal(m: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "名称": m.get("name") or m.get("名称") or "",
        "规格": m.get("spec") or m.get("规格") or "",
        "数量": material_quantity(m),
        "单重_kg": float(m.get("weight_kg") or m.get("单重_kg") or 0),
        "总重_kg": float(
            m.get("total_weight_kg")
            or m.get("总重_kg")
            or float(m.get("weight_kg") or m.get("单重_kg") or 0) * material_quantity(m)
        ),
        "外尺寸_mm": {
            "长": float(m.get("length_mm") or (m.get("sizeMm") or {}).get("l") or (m.get("外尺寸_mm") or {}).get("长") or 0),
            "宽": float(m.get("width_mm") or (m.get("sizeMm") or {}).get("w") or (m.get("外尺寸_mm") or {}).get("宽") or 0),
            "高": float(m.get("height_mm") or (m.get("sizeMm") or {}).get("h") or (m.get("外尺寸_mm") or {}).get("高") or 0),
        },
        "备注": m.get("remark") or m.get("备注") or "",
        "加工件编号": m.get("part_no") or m.get("id") or m.get("加工件编号") or "",
        "id": m.get("id") or "",
        "category": m.get("category") or "",
    }


def material_internal_to_api(m: Dict[str, Any], idx: int = 1) -> Dict[str, Any]:
    dims = m.get("外尺寸_mm") or {}
    qty = int(m.get("数量") or 1)
    unit = float(m.get("单重_kg") or 0)
    total = float(m.get("总重_kg") or unit * qty)
    mid = m.get("id") or m.get("加工件编号") or f"M{idx:03d}"
    L = float(dims.get("长") or 0)
    cat = m.get("category") or classify_material(L, unit, total)
    return {
        "id": mid,
        "name": m.get("名称") or "",
        "spec": m.get("规格") or "",
        "length_mm": L,
        "width_mm": float(dims.get("宽") or 0),
        "height_mm": float(dims.get("高") or 0),
        "weight_kg": unit,
        "quantity": qty,
        "total_weight_kg": round(total, 3),
        "category": cat,
    }


def classify_material(
    length_mm: float,
    weight_kg: float,
    total_kg: float,
    *,
    height_mm: float = 0.0,
    width_mm: float = 0.0,
    text: str = "",
) -> str:
    try:
        from packing_assistant.knowledge import classify_by_kb

        return classify_by_kb(
            length_mm,
            weight_kg,
            total_kg,
            height_mm=height_mm,
            width_mm=width_mm,
            text=text,
        )
    except Exception:
        if length_mm >= 4000:
            return "超长件"
        if 0 < height_mm <= 80 and length_mm >= 1500:
            return "薄板"
        if weight_kg >= 200 or total_kg >= 1500:
            return "重件"
        return "普通件"


def box_internal_to_api(b: Dict[str, Any]) -> Dict[str, Any]:
    """packing 工具中文输出 → api-spec boxes。"""
    if "box_id" in b and "outer_size_mm" in b:
        # 已是 API 形态：仍补齐体积字段别名，避免缺键
        out = dict(b)
        if out.get("content_m3") is None and out.get("content_volume_m3") is not None:
            out["content_m3"] = out.get("content_volume_m3")
        return out
    dims = b.get("外尺寸_mm") or b.get("outer_size_mm") or {}
    content_in = b.get("装载内容") or b.get("content") or []
    content = []
    for c in content_in:
        cdims = c.get("outer_size_mm") or c.get("外尺寸_mm") or {}
        item = {
            "material_id": c.get("material_id") or c.get("加工件编号") or "",
            "name": c.get("name") or c.get("名称") or "",
            "quantity": int(c.get("quantity") or c.get("数量") or 1),
            # 守恒核对：来自装箱单哪一行；split_of > 1 表示这一条是某一件按质量切出的 1/split_of
            "source_material_id": c.get("source_material_id") or c.get("源编号")
            or c.get("material_id") or c.get("加工件编号") or "",
            "split_of": int(c.get("split_of") or c.get("质量拆分份数") or 1),
        }
        line_kg = c.get("weight_kg") if c.get("weight_kg") is not None else c.get("总重_kg")
        if line_kg is not None:
            item["weight_kg"] = float(line_kg)
        if cdims:
            item["outer_size_mm"] = {
                "length": float(cdims.get("length") or cdims.get("长") or 0),
                "width": float(cdims.get("width") or cdims.get("宽") or 0),
                "height": float(cdims.get("height") or cdims.get("高") or 0),
            }
        content.append(item)
    special = b.get("特殊属性") or b.get("special_attributes") or []
    struct = b.get("结构计算") or b.get("structure_calc") or {}
    detail = b.get("structure_detail") or {}
    if not detail and struct:
        detail = {
            "safety_factor_gamma": struct.get("safety_factor_gamma"),
            "design_load_kg": struct.get("design_load_kg"),
            "section_used": struct.get("section_used"),
            "bottom_bending": struct.get("bottom_bending"),
            "frame_stability": struct.get("frame_stability"),
            "local_bearing": struct.get("local_bearing"),
            "lifting_points": struct.get("lifting_points"),
            "summary": struct.get("summary"),
            "calc_report_md": struct.get("calc_report_md"),
        }
    return {
        "box_id": b.get("箱号") or b.get("box_id") or "",
        "box_type": b.get("箱型") or b.get("box_type") or "",
        "base_box_type": b.get("base_box_type") or "",
        "outer_size_mm": {
            "length": float(dims.get("长") or dims.get("length") or 0),
            "width": float(dims.get("宽") or dims.get("width") or 0),
            "height": float(dims.get("高") or dims.get("height") or 0),
        },
        "gross_weight_kg": float(b.get("毛重_kg") or b.get("gross_weight_kg") or 0),
        "net_weight_kg": float(b.get("净重_kg") or b.get("net_weight_kg") or 0),
        "content": content,
        "contents": content,  # 别名，避免漏读
        "special_attributes": list(special),
        "reinforcement": b.get("reinforcement")
        or (struct.get("底梁建议") or {}).get("截面建议_mm")
        or "",
        "structure_conclusion": b.get("结构结论") or b.get("structure_conclusion") or "",
        "structure_calc": struct,
        "structure_detail": detail,
        "crate_fill_ratio": b.get("crate_fill_ratio"),
        "content_m3": b.get("content_m3"),
        "outer_m3": b.get("outer_m3"),
        "booking_volume_m3": b.get("booking_volume_m3"),
        "customized_outer": b.get("customized_outer") or b.get("定制外廓"),
        "content_max_length_mm": b.get("content_max_length_mm"),
        "stackable": bool(b.get("stackable")),
        "prefer_bottom": bool(b.get("prefer_bottom")),
        "max_stack_layers": b.get("max_stack_layers"),
        "two_row_ok": b.get("two_row_ok"),
        "section_too_large": b.get("section_too_large"),
        "fits_container": b.get("fits_container"),
    }


def box_api_to_internal(b: Dict[str, Any]) -> Dict[str, Any]:
    """snake_case box → consolidation 等内部工具（透传体积字段）。"""
    if "外尺寸_mm" in b:
        # 已是内部形态：仍确保体积键存在
        out = dict(b)
        for k in ("content_m3", "crate_fill_ratio", "outer_m3", "booking_volume_m3"):
            if k not in out and b.get(k) is not None:
                out[k] = b.get(k)
        return out
    outer = b.get("outer_size_mm") or {}
    content_in = b.get("content") or b.get("contents") or b.get("装载内容") or []
    content = []
    for c in content_in:
        cdims = c.get("outer_size_mm") or c.get("外尺寸_mm") or {}
        item = {
            "material_id": c.get("material_id") or c.get("加工件编号") or "",
            "名称": c.get("name") or c.get("名称") or "",
            "name": c.get("name") or c.get("名称") or "",
            "数量": int(c.get("quantity") or c.get("数量") or 1),
            "quantity": int(c.get("quantity") or c.get("数量") or 1),
        }
        if cdims:
            item["外尺寸_mm"] = {
                "长": float(cdims.get("length") or cdims.get("长") or 0),
                "宽": float(cdims.get("width") or cdims.get("宽") or 0),
                "高": float(cdims.get("height") or cdims.get("高") or 0),
            }
            item["outer_size_mm"] = {
                "length": float(cdims.get("length") or cdims.get("长") or 0),
                "width": float(cdims.get("width") or cdims.get("宽") or 0),
                "height": float(cdims.get("height") or cdims.get("高") or 0),
            }
        content.append(item)
    return {
        "箱号": b.get("box_id") or "",
        "箱型": b.get("box_type") or "",
        "外尺寸_mm": {
            "长": float(outer.get("length") or 0),
            "宽": float(outer.get("width") or 0),
            "高": float(outer.get("height") or 0),
        },
        "毛重_kg": float(b.get("gross_weight_kg") or 0),
        "净重_kg": float(b.get("net_weight_kg") or 0),
        "特殊属性": list(b.get("special_attributes") or []),
        "结构结论": b.get("structure_conclusion") or "",
        "装载内容": content,
        "content": content,
        # 订柜体积字段透传（1D 回落/consolidation 后再估柜不丢）
        "crate_fill_ratio": b.get("crate_fill_ratio"),
        "content_m3": b.get("content_m3"),
        "outer_m3": b.get("outer_m3"),
        "booking_volume_m3": b.get("booking_volume_m3"),
        "stackable": bool(b.get("stackable")),
        "prefer_bottom": bool(b.get("prefer_bottom")),
        "max_stack_layers": b.get("max_stack_layers"),
    }


def boxes_to_internal(boxes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [box_api_to_internal(b) for b in boxes]


def boxes_to_api(boxes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [box_internal_to_api(b) for b in boxes]
