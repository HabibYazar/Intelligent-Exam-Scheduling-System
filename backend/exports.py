from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from xml.sax.saxutils import escape


def xlsx_bytes(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "Exam schedule"
    ws.append(["Exam","Date","Start","End","Rooms"])
    for row in rows:
        ws.append([row[k] for k in ("exam","date","start","end","room")])
        for cell in ws[ws.max_row]:
            cell.data_type = "s"
    for cell in ws[1]:
        cell.font = Font(bold=True,color="FFFFFF")
        cell.fill = PatternFill("solid",fgColor="24584F")
    for col,width in zip("ABCDE",(24,15,12,12,50)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def pdf_bytes(rows):
    buf = BytesIO()
    styles = getSampleStyleSheet()
    cells = [["Exam","Date","Start","End","Rooms"]]
    for row in rows:
        cells.append([Paragraph(escape(str(row[k])),styles["BodyText"])
                      for k in ("exam","date","start","end","room")])
    table = Table(cells,colWidths=[100,75,45,45,180],repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#24584f")),
                               ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                               ("VALIGN",(0,0),(-1,-1),"TOP"),
                               ("GRID",(0,0),(-1,-1),0.3,colors.lightgrey)]))
    SimpleDocTemplate(buf).build([Paragraph("IESS - Exam schedule",styles["Title"]),table])
    return buf.getvalue()
