"""Selectable vector timetable exports: one complete table per active date."""
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
import re
import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from backend.calendar_policy import effective_data

PALETTE = {
    "blue":("#e6f0ff","#3977c7"), "green":("#e5f4e8","#2f8b55"),
    "purple":("#f0e9ff","#8253c7"), "orange":("#fff0df","#c96f20"),
    "pink":("#fce8f2","#bd4e89"), "cyan":("#dff4f5","#16858b"),
    "gold":("#fff5c9","#a78111"), "slate":("#edf0f5","#65748a"),
}
KNOWN={"CENG":"blue","SENG":"purple","IE":"green","MATH":"orange","EEE":"cyan","ENG":"pink"}
WEEKDAYS=("Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi","Pazar")
VIEWS={"week":"Periyot görünümü","agenda":"Günlük liste","room":"Salon görünümü"}
FONT_DIR=Path(reportlab.__file__).parent/"fonts"
# ReportLab ships these Unicode TrueType fonts, including Turkish characters.
for name, filename in (("IESS-Regular","Vera.ttf"),("IESS-Bold","VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name,str(FONT_DIR/filename)))


def exam_color(exam, overrides):
    if overrides.get(exam) in PALETTE:
        return overrides[exam]
    match=re.match(r"^[A-Za-z]+",exam)
    prefix=match.group() if match else exam
    return KNOWN.get(prefix,list(PALETTE)[sum(ord(c) for c in prefix)%len(PALETTE)])


def time_label(value, end=False):
    t=value%1440
    if end and t==0:
        return "24:00"
    return f"{t//60:02d}:{t%60:02d}"


def txt(value, bold=False, size=11, light=False):
    return Paragraph(escape(str(value)),ParagraphStyle(
        "cell",fontName="IESS-Bold" if bold else "IESS-Regular",
        fontSize=size,leading=size*1.35,textColor=colors.white if light else colors.HexColor("#192b3e"),
        splitLongWords=True,spaceAfter=0,spaceBefore=0))


def stack(*items):
    return list(items)


def make_rows(payload,run,data):
    names=payload.get("course_names",{})
    result=run["result"]
    rows=defaultdict(list)
    for exam,start in sorted(result["starts"].items(),key=lambda p:(p[1],p[0])):
        allocations=result["rooms"][exam]
        rooms=data.get("room_priority") or sorted(data["capacities"])
        rows[start].append({"exam":exam,"name":names.get(exam,""),"start":start,
            "end":start+data["durations"][exam],"rooms":allocations,
            "room_text":", ".join(r for r in rooms if r in allocations),
            "students":sum(a["seats"] for a in allocations.values())})
    return rows


def time_range(a,b):
    return time_label(a)+" - "+time_label(b,True)


def course_card(r, room=None):
    parts=[txt(r["exam"],True,12)]
    if r["name"]:
        parts.append(txt(r["name"],size=10))
    if room is None:
        parts.extend([txt(time_range(r["start"],r["end"]),size=10),
                      txt(r["room_text"],size=10),txt(f'{r["students"]} öğrenci',size=10)])
    else:
        rid,cap=room
        parts.extend([txt(time_range(r["start"],r["end"]),size=10),
                      txt(f'{r["rooms"][rid]["seats"]} / {cap} kişi',size=10)])
    return stack(*parts)


def daily_table(view, periods, rows, room_order, capacities, overrides):
    body=[]
    styles=[]
    def paint(row,col,exam):
        bg,accent=PALETTE[exam_color(exam,overrides)]
        styles.extend([("BACKGROUND",(col,row),(col,row),colors.HexColor(bg)),
                       ("LINEBEFORE",(col,row),(col,row),2,colors.HexColor(accent))])
    if view=="room":
        widths=[96]+[122]*len(room_order)
        header=["Periyot"]+[r+" / "+str(capacities[r])+" koltuk" for r in room_order]
        for a,b in periods:
            line=[txt(time_range(a,b),True)]
            by_room=defaultdict(list)
            for r in rows.get(a,[]):
                for room in r["rooms"]:
                    by_room[room].append(r)
            for i,room in enumerate(room_order,1):
                assigned=by_room[room]
                if assigned:
                    # Verified runs can assign at most one exam to this room in a period.
                    line.append(course_card(assigned[0],(room,capacities[room])))
                    paint(len(body)+1,i,assigned[0]["exam"])
                else:
                    line.append(txt("Boş",size=10))
            body.append(line)
    elif view=="agenda":
        widths=[110,108,250,190,90]
        header=["Saat","Ders kodu","Ders adı","Salonlar","Öğrenci"]
        for a,b in periods:
            entries=rows.get(a,[])
            if not entries:
                body.append([txt(time_range(a,b),True),txt("Boş"),"","",""])
            for r in entries:
                body.append([txt(time_range(r["start"],r["end"])),txt(r["exam"],True),
                             txt(r["name"] or "-"),txt(r["room_text"]),txt(r["students"])])
                paint(len(body),1,r["exam"])
    else:
        # Like the weekly board, but each date occupies its own complete page.
        count=4
        widths=[100]+[172]*count
        header=["Periyot"]+[f"Sınav {i+1}" for i in range(count)]
        for a,b in periods:
            entries=rows.get(a,[])
            chunks=[entries[i:i+count] for i in range(0,len(entries),count)] or [[]]
            first=len(body)+1
            for chunk in chunks:
                line=[txt(time_range(a,b),True) if len(body)+1==first else ""]
                for i,r in enumerate(chunk,1):
                    line.append(course_card(r))
                    paint(len(body)+1,i,r["exam"])
                line.extend([txt("Boş",size=10)]*(count-len(chunk)))
                body.append(line)
            if len(chunks)>1:
                styles.append(("SPAN",(0,first),(0,len(body))))
    table=Table([[txt(h,True,11,True) for h in header]]+body,colWidths=widths)
    table.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#17394b")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f4f7fa")]),
        ("GRID",(0,0),(-1,-1),0.45,colors.HexColor("#c7d3df")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),9),("RIGHTPADDING",(0,0),(-1,-1),9),
        ("TOPPADDING",(0,0),(-1,-1),9),("BOTTOMPADDING",(0,0),(-1,-1),9),
    ]+styles))
    return table,sum(widths)


def schedule_pdf(payload,run,view="week",overrides=None):
    if view not in VIEWS:
        raise ValueError("Geçersiz PDF görünümü.")
    overrides=overrides or {}
    data=effective_data(payload,run["configuration"])
    origin=run["configuration"].get("start_date")
    if not origin:
        raise ValueError("PDF için takvim başlangıç tarihi gerekli.")
    origin=date.fromisoformat(origin) if isinstance(origin,str) else origin
    periods_by_day=defaultdict(list)
    for a,b in sorted(data["windows"]):
        periods_by_day[a//1440].append((a,b))
    rows=make_rows(payload,run,data)
    order=data.get("room_priority") or sorted(data["capacities"])
    buf=BytesIO()
    c=canvas.Canvas(buf,pageCompression=1)
    c.setTitle("IESS - Sınav takvimi")
    c.setAuthor("IESS")
    margin=28
    total=len(periods_by_day)
    for page,(day,periods) in enumerate(sorted(periods_by_day.items()),1):
        table,tw=daily_table(view,periods,rows,order,data["capacities"],overrides)
        _,th=table.wrap(tw,14400)
        basew,baseh=landscape(A3 if view=="room" else A4)
        width=max(basew,tw+2*margin)
        height=max(baseh,th+135)
        # Do not silently clip or split a day into several tables/pages.
        if max(width,height)>14400:
            raise ValueError("Gün tablosu PDF sayfa boyutu sınırını aşıyor. Daha kısa tarih kapsamı veya farklı görünüm kullanın.")
        c.setPageSize((width,height))
        c.setFillColor(colors.HexColor("#136e71"))
        c.roundRect(margin,height-46,44,22,5,fill=1,stroke=0)
        c.setFillColor(colors.white)
        c.setFont("IESS-Bold",11)
        c.drawCentredString(margin+22,height-39,"IESS")
        c.setFillColor(colors.HexColor("#192b3e"))
        c.setFont("IESS-Bold",19)
        c.drawString(margin+56,height-42,"Sınav takvimi")
        c.setFont("IESS-Regular",11)
        c.drawRightString(width-margin,height-40,VIEWS[view])
        dt=origin+timedelta(days=day)
        c.setFont("IESS-Bold",15)
        c.drawString(margin,height-70,dt.strftime("%d.%m.%Y")+"  "+WEEKDAYS[dt.weekday()])
        n=sum(len(rows.get(a,[])) for a,b in periods)
        c.setFont("IESS-Regular",11)
        c.drawRightString(width-margin,height-70,f"{n} sınav  |  {len(periods)} periyot")
        table.drawOn(c,margin,height-88-th)
        c.setStrokeColor(colors.HexColor("#c7d3df"))
        c.line(margin,34,width-margin,34)
        c.setFont("IESS-Regular",10)
        c.drawString(margin,19,"IESS  |  Sınav programı")
        c.drawRightString(width-margin,19,f"{page} / {total}")
        c.showPage()
    c.save()
    return buf.getvalue()
