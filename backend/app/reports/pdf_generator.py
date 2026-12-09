"""PDF Advisory Card generator using ReportLab."""

from __future__ import annotations

import io
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_advisory_pdf(
    report_data: Dict[str, Any],
    prediction_data: Dict[str, Any],
    advisory_data: Dict[str, Any],
    shap_data: Dict[str, Any] | None = None,
) -> bytes:
    """Generate a clean, printable SoilSense Soil Health & Fertilizer Advisory Card PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SoilTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#1b5e20"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "SoilSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SoilH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1b5e20"),
        spaceBefore=8,
        spaceAfter=4,
    )

    story: List[Any] = []
    story.append(Paragraph("SoilSense - Soil Nitrogen & Fertilizer Advisory Card", title_style))
    story.append(
        Paragraph(
            f"District: {report_data.get('district', 'N/A')} | "
            f"Taluk: {report_data.get('taluk', 'N/A')} | "
            f"Village: {report_data.get('village', 'N/A')} | "
            f"Zone: {report_data.get('agro_climatic_zone', 'N/A')}",
            sub_style,
        )
    )

    # 1. Prediction Summary
    story.append(Paragraph("1. Nitrogen Status Prediction", h2_style))
    pred_table_data = [
        ["Predicted Nitrogen Status", prediction_data.get("predicted_status", "N/A")],
        ["Confidence", f"{round(float(prediction_data.get('confidence', 0)) * 100, 1)}%"],
        ["Model Used", f"{prediction_data.get('model_name', 'N/A')} ({prediction_data.get('model_mode', 'full')} mode)"],
        ["Crop & Farm Size", f"{advisory_data.get('crop_name_en', '')} | {advisory_data.get('farm_size_acres', 1.0)} acre(s)"],
    ]
    t1 = Table(pred_table_data, colWidths=[65 * mm, 110 * mm])
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f8e9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t1)
    story.append(Spacer(1, 6))

    # 2. Fertilizer Quantities
    story.append(Paragraph("2. Recommended Fertilizer Quantities", h2_style))
    per_acre = advisory_data.get("fertilizer_kg_acre", {})
    total_farm = advisory_data.get("fertilizer_total_farm_kg", {})
    per_ha = advisory_data.get("fertilizer_kg_ha", {})
    fert_rows = [
        ["Fertilizer", "Per Acre (kg)", f"Total for {advisory_data.get('farm_size_acres', 1.0)} Acre(s) (kg)", "Per Hectare (kg)"],
        ["DAP (18-46-0)", str(per_acre.get("DAP", 0)), str(total_farm.get("DAP", 0)), str(per_ha.get("DAP", 0))],
        ["Urea (46% N)", str(per_acre.get("Urea", 0)), str(total_farm.get("Urea", 0)), str(per_ha.get("Urea", 0))],
        ["MOP (60% K2O)", str(per_acre.get("MOP", 0)), str(total_farm.get("MOP", 0)), str(per_ha.get("MOP", 0))],
    ]
    t2 = Table(fert_rows, colWidths=[45 * mm, 40 * mm, 50 * mm, 40 * mm])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t2)
    story.append(Spacer(1, 6))

    # 3. Split Schedule
    story.append(Paragraph("3. Split Application Schedule", h2_style))
    split_rows = [["Stage", "DAP (kg/acre)", "Urea (kg/acre)", "MOP (kg/acre)"]]
    for sp in advisory_data.get("split_schedule_en", []):
        split_rows.append([
            sp.get("stage", ""),
            str(sp.get("dap_kg_acre", 0)),
            str(sp.get("urea_kg_acre", 0)),
            str(sp.get("mop_kg_acre", 0)),
        ])
    t3 = Table(split_rows, colWidths=[75 * mm, 33 * mm, 33 * mm, 34 * mm])
    t3.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f5e9")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t3)
    story.append(Spacer(1, 6))

    # 4. SHAP Explanation
    if shap_data and shap_data.get("top_factors"):
        story.append(Paragraph("4. Key Soil Factors (SHAP Explanation)", h2_style))
        story.append(Paragraph(shap_data.get("summary_en", ""), styles["Normal"]))
        story.append(Spacer(1, 4))
        shap_rows = [["Soil Parameter", "Measured Value", "SHAP Impact", "Effect"]]
        for f in shap_data["top_factors"][:6]:
            shap_rows.append([
                f.get("label_en", f.get("feature", "")),
                str(f.get("value", "N/A")),
                f"{f.get('shap_value', 0):+.4f}",
                f.get("direction", ""),
            ])
        t4 = Table(shap_rows, colWidths=[70 * mm, 35 * mm, 35 * mm, 35 * mm])
        t4.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t4)
        story.append(Spacer(1, 6))

    # 5. Soil Health Alerts & Agronomic Notes
    alerts = advisory_data.get("soil_alerts", [])
    if alerts:
        story.append(Paragraph("5. Soil Health Alerts", h2_style))
        for al in alerts:
            story.append(Paragraph(f"- <b>{al.get('title_en')}</b>: {al.get('message_en')}", styles["Normal"]))
        story.append(Spacer(1, 6))

    story.append(Paragraph(f"<b>Agronomic Rule:</b> {advisory_data.get('explanation_en', '')}", styles["Normal"]))
    story.append(Paragraph(f"<b>Reference:</b> {advisory_data.get('source', '')}", sub_style))
    story.append(Paragraph(f"<b>Advisory Notice:</b> {advisory_data.get('guidance_type_en', '')}", sub_style))

    doc.build(story)
    buf.seek(0)
    return buf.read()
