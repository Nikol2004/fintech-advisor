from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors

def build_pdf_report(
    path,
    user,
    risk,
    base_allocation,
    adjusted_allocation,
    sentiment_values,
    explanation
):
    """
    Generates a clean PDF report stored at `path`.
    """

    styles = getSampleStyleSheet()
    normal = styles["Normal"]
    title = styles["Title"]
    subtitle = styles["Heading2"]

    doc = SimpleDocTemplate(path, pagesize=A4)
    story = []

    # ------------------------------------------------------------
    # Title
    # ------------------------------------------------------------
    story.append(Paragraph("Personal Investment Report", title))
    story.append(Spacer(1, 0.5*cm))

    # ------------------------------------------------------------
    # User
    # ------------------------------------------------------------
    story.append(Paragraph(f"<b>User:</b> {user}", normal))
    story.append(Paragraph(f"<b>Risk profile:</b> {risk['label']} (score {risk['score']})", normal))
    story.append(Spacer(1, 0.5*cm))

    # ------------------------------------------------------------
    # Market & Sentiment Summary
    # ------------------------------------------------------------
    story.append(Paragraph("Market & Sentiment Overview", subtitle))
    story.append(Spacer(1, 0.2*cm))

    mo = sentiment_values
    summary_data = [
        ["Market mood score", f"{mo['market_mood']:.2f}"],
        ["Sector mood (tech sentiment)", f"{mo['sector_mood']:.2f}"],
        ["News sentiment", f"{mo['news_sent']:.2f}"],
    ]
    table = Table(summary_data, colWidths=[6*cm, 4*cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("BOX", (0,0), (-1,-1), 1, colors.black),
        ("INNERGRID", (0,0), (-1,-1), 0.5, colors.grey)
    ]))
    story.append(table)
    story.append(Spacer(1, 0.7*cm))

    # ------------------------------------------------------------
    # Base Allocation
    # ------------------------------------------------------------
    story.append(Paragraph("Base Portfolio Allocation", subtitle))
    story.append(Spacer(1, 0.2*cm))

    base_data = [["Asset", "Percent"]]
    for row in base_allocation:
        base_data.append([row["Asset"], f"{row['Percent']}%"])

    table = Table(base_data, colWidths=[8*cm, 3*cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("BOX", (0,0), (-1,-1), 1, colors.black),
        ("INNERGRID", (0,0), (-1,-1), 0.5, colors.grey)
    ]))
    story.append(table)
    story.append(Spacer(1, 0.7*cm))

    # ------------------------------------------------------------
    # Adjusted Allocation
    # ------------------------------------------------------------
    story.append(Paragraph("Adjusted Portfolio Allocation", subtitle))
    story.append(Spacer(1, 0.2*cm))

    adj_data = [["Asset", "Percent"]]
    for row in adjusted_allocation:
        adj_data.append([row["Asset"], f"{row['Percent']}%"])

    table = Table(adj_data, colWidths=[8*cm, 3*cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("BOX", (0,0), (-1,-1), 1, colors.black),
        ("INNERGRID", (0,0), (-1,-1), 0.5, colors.grey)
    ]))
    story.append(table)
    story.append(Spacer(1, 1*cm))

    # ------------------------------------------------------------
    # Explanation
    # ------------------------------------------------------------
    story.append(Paragraph("AI Explanation", subtitle))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(explanation.replace("\n", "<br/>"), normal))

    # ------------------------------------------------------------
    # Build PDF
    # ------------------------------------------------------------
    doc.build(story)
