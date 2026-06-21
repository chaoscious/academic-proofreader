"""
report_generator.py
将错误列表转换为多种输出格式：TXT 报告、Excel 表格、DataFrame
"""

import io
from typing import List, Dict
from datetime import datetime

import pandas as pd
import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter


# ─────────────────────────────────────────────────────────────────────────────
# 错误类型映射
# ─────────────────────────────────────────────────────────────────────────────

ERROR_TYPE_LABELS = {
    "factual_error": "事实性错误",
    "conceptual_error": "概念性错误",
    "procedural_error": "程序性错误",
    "metacognitive_error": "元认知错误",
}

ERROR_TYPE_COLORS = {
    "factual_error": "FFF2CC",       # 黄
    "conceptual_error": "FCE4D6",    # 橙
    "procedural_error": "DDEBF7",    # 蓝
    "metacognitive_error": "E2EFDA", # 绿
}

CONFIDENCE_COLORS = {
    "高": "C6EFCE",   # 深绿
    "中": "FFEB9C",   # 黄
    "低": "FFC7CE",   # 红
}


def to_dataframe(errors: List[Dict]) -> pd.DataFrame:
    """将错误列表转为标准 DataFrame"""
    rows = []
    for i, e in enumerate(errors, 1):
        rows.append({
            "序号": i,
            "错误类型": ERROR_TYPE_LABELS.get(
                e.get("错误类型", ""), e.get("错误类型", "未知")
            ),
            "错误原文": e.get("错误原文", ""),
            "错误说明": e.get("错误说明", ""),
            "正确内容": e.get("正确内容", ""),
            "修改建议": e.get("修改建议", ""),
            "置信度": e.get("置信度", ""),
        })
    return pd.DataFrame(rows)


def to_excel_bytes(errors: List[Dict], doc_name: str = "待校对文档") -> bytes:
    """生成美观的 Excel 报告，返回 bytes"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "校对报告"

    # ── 标题行 ──
    ws.merge_cells("A1:G1")
    title_cell = ws["A1"]
    title_cell.value = f"📋 智能学术校对报告 — {doc_name}"
    title_cell.font = Font(name="微软雅黑", size=14, bold=True, color="FFFFFF")
    title_cell.fill = PatternFill("solid", fgColor="2E4053")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    # ── 生成时间行 ──
    ws.merge_cells("A2:G2")
    time_cell = ws["A2"]
    time_cell.value = f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}    共发现 {len(errors)} 个潜在错误"
    time_cell.font = Font(name="微软雅黑", size=10, color="666666")
    time_cell.fill = PatternFill("solid", fgColor="F2F3F4")
    time_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 22

    # ── 表头行 ──
    headers = ["序号", "错误类型", "错误原文", "错误说明", "正确内容", "修改建议", "置信度"]
    col_widths = [6, 14, 35, 40, 35, 40, 8]
    header_fill = PatternFill("solid", fgColor="1A5276")

    thin_border = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    for col_idx, (header, width) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.row_dimensions[3].height = 20

    # ── 数据行 ──
    for row_idx, e in enumerate(errors, 4):
        error_type_raw = e.get("错误类型", "")
        confidence = e.get("置信度", "")
        row_color = ERROR_TYPE_COLORS.get(error_type_raw, "FFFFFF")
        row_fill = PatternFill("solid", fgColor=row_color)
        conf_fill = PatternFill("solid", fgColor=CONFIDENCE_COLORS.get(confidence, "FFFFFF"))

        values = [
            row_idx - 3,
            ERROR_TYPE_LABELS.get(error_type_raw, error_type_raw),
            e.get("错误原文", ""),
            e.get("错误说明", ""),
            e.get("正确内容", ""),
            e.get("修改建议", ""),
            confidence,
        ]

        for col_idx, value in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = Font(name="微软雅黑", size=9)
            cell.alignment = Alignment(
                vertical="top", wrap_text=True,
                horizontal="center" if col_idx in (1, 2, 7) else "left"
            )
            cell.border = thin_border
            # 最后一列（置信度）用特殊颜色
            if col_idx == 7:
                cell.fill = conf_fill
                cell.font = Font(name="微软雅黑", size=9, bold=True)
            else:
                cell.fill = row_fill

        ws.row_dimensions[row_idx].height = 60

    # ── 冻结首行 ──
    ws.freeze_panes = "A4"

    # ── 汇总 Sheet ──
    ws2 = wb.create_sheet("错误分类统计")
    ws2["A1"] = "错误类型"
    ws2["B1"] = "数量"
    ws2["A1"].font = Font(bold=True)
    ws2["B1"].font = Font(bold=True)

    counts: Dict[str, int] = {}
    for e in errors:
        label = ERROR_TYPE_LABELS.get(e.get("错误类型", ""), "未知")
        counts[label] = counts.get(label, 0) + 1

    for r, (label, cnt) in enumerate(counts.items(), 2):
        ws2.cell(row=r, column=1, value=label)
        ws2.cell(row=r, column=2, value=cnt)
    ws2.column_dimensions["A"].width = 18
    ws2.column_dimensions["B"].width = 8

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_txt_report(errors: List[Dict], doc_name: str = "待校对文档") -> str:
    """生成 negative.txt 风格的文本报告"""
    lines = [
        f"智能学术校对报告",
        f"校对文档：{doc_name}",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"共发现错误：{len(errors)} 处",
        "=" * 60,
        "",
    ]

    # 按错误类型分组
    groups: Dict[str, List[Dict]] = {}
    for e in errors:
        t = e.get("错误类型", "unknown")
        groups.setdefault(t, []).append(e)

    type_order = ["factual_error", "conceptual_error", "procedural_error", "metacognitive_error"]
    section_names = {
        "factual_error": "一、事实性错误（Factual Errors）",
        "conceptual_error": "二、概念性错误（Conceptual Errors）",
        "procedural_error": "三、程序性错误（Procedural Errors）",
        "metacognitive_error": "四、元认知错误（Metacognitive Errors）",
    }
    section_descs = {
        "factual_error": "指涉及具体数据、人名、数量等可直接验证的事实性信息被篡改。",
        "conceptual_error": "指概念与概念之间的关系被错误表述，包括理论框架、因果关系等被篡改。",
        "procedural_error": "指涉及方法、技术、实验流程、分析标准及操作参数等程序性知识被篡改。",
        "metacognitive_error": "指研究者在研究路径、方法论认知、自我监控等元认知层面的判断被错误表述。",
    }

    err_counter = 1
    for t in type_order:
        group = groups.get(t, [])
        if not group:
            continue
        lines.append(section_names.get(t, t))
        lines.append(section_descs.get(t, ""))
        lines.append("")

        for e in group:
            lines.append(f"错误{err_counter}：{e.get('错误原文', '')[:30]}...")
            lines.append("")
            lines.append(e.get("错误说明", ""))
            lines.append("")
            lines.append(f"原始正确内容：{e.get('正确内容', '')}")
            lines.append("")
            lines.append(f"修改建议：{e.get('修改建议', '')}")
            lines.append(f"置信度：{e.get('置信度', '')}")
            lines.append("")
            err_counter += 1

    # 处理其他类型
    for t, group in groups.items():
        if t not in type_order:
            lines.append(f"其他错误（{t}）")
            for e in group:
                lines.append(f"错误{err_counter}：{e.get('错误原文', '')}")
                lines.append(f"正确内容：{e.get('正确内容', '')}")
                lines.append(f"修改建议：{e.get('修改建议', '')}")
                lines.append("")
                err_counter += 1

    return "\n".join(lines)
