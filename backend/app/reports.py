"""IST calendar periods, counts and local reports. Never embed camera images."""

import csv
import io
import os
import subprocess
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psutil
from fastapi import APIRouter, Depends, Query, Response
from reportlab.pdfgen.canvas import Canvas

from . import auth, inputs
from .database import audit, first, rows, tx
from .inference import detector

IST = ZoneInfo("Asia/Kolkata")
router = APIRouter(dependencies=[Depends(auth.current)])


def date(t):
    return datetime.fromtimestamp(t, IST)


def period(days: int = Query(7, ge=1, le=90), camera: str = ""):
    now = date(time.time())
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    return {"a": start.timestamp(), "b": now.timestamp(), "c": camera}


def ledger(scope):
    return rows(
        """SELECT i.id,i.confirmed,c.name AS camera,i.track,i.category,i.zone_name,i.priority,i.state,
        i.ack,i.disposition,i.confidence,i.source,i.media_time FROM incidents i JOIN cameras c ON c.id=i.camera
        WHERE i.confirmed>=:a AND i.confirmed<:b AND ((:c='' AND i.source!='file') OR i.camera=:c) ORDER BY i.confirmed DESC""",
        **scope,
    )


@router.get("/analytics/overview")
def overview(scope=Depends(period)):
    items = ledger(scope)
    counts = first(
        """SELECT COALESCE(sum(compliant),0) AS good,COALESCE(sum(violation),0) AS bad,
        COALESCE(sum(unknown),0) AS unknown FROM samples WHERE created>=:a AND created<:b AND ((:c='' AND source!='file') OR camera=:c)""",
        **scope,
    )
    current = first(
        """SELECT count(*) AS active FROM incidents WHERE state='ACTIVE' AND ((:c='' AND source!='file') OR camera=:c)""",
        c=scope["c"],
    )
    known = counts["good"] + counts["bad"]
    reviewed = [r for r in items if r["disposition"]]
    today = date(scope["b"]).replace(hour=0, minute=0, second=0, microsecond=0)
    day = date(scope["a"])
    hourly = day == today
    pattern = "%H:00" if hourly else "%d %b"
    bins = Counter(date(r["confirmed"]).strftime(pattern) for r in items)
    series = []
    while day.timestamp() <= scope["b"]:
        key = day.strftime(pattern)
        series.append({"label": key, "count": bins[key]})
        day += timedelta(hours=1) if hourly else timedelta(days=1)
    return dict(
        **scope,
        **counts,
        **current,
        series=series,
        total=len(items),
        reviewed=len(reviewed),
        today=sum(r["confirmed"] >= today.timestamp() for r in items),
        pending=len(items) - len(reviewed),
        review_required=sum(r["state"] == "REVIEW_REQUIRED" for r in items),
        rejected=sum(r["disposition"] == "False positive" for r in reviewed),
        compliance=round(counts["good"] * 100 / known, 1) if known else None,
        by_category=Counter(r["category"] for r in items),
        by_zone=Counter(r["zone_name"] for r in items),
    )


@router.get("/system/model")
def model():
    return detector.status


def gpu_load():
    if os.name != "nt" or "SystemRoot" not in os.environ:
        return None
    path = Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"
    if not path.is_file():
        return None
    try:
        value = subprocess.check_output(
            [str(path), "-i", "0", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            timeout=2,
            stderr=subprocess.DEVNULL,
            **inputs.process_options(),
        )
        return int(value)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


@router.get("/system/metrics")
def metrics(u=Depends(auth.admin)):
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "gpu_percent": gpu_load(),
        "ram_mb": round(psutil.Process().memory_info().rss / 1048576),
        "available_mb": round(psutil.virtual_memory().available / 1048576),
    }


def export_data(scope, user, format):
    items = ledger(scope)
    with tx() as q:
        audit(q, user["login"], "report." + format, scope["c"])
    for row in items:
        row["confirmed"] = date(row["confirmed"]).strftime("%Y-%m-%d %H:%M:%S")
    return items


def safe(cell):
    return (
        "'" + cell
        if isinstance(cell, str) and cell.lstrip().startswith(("=", "+", "-", "@"))
        else cell
    )


def metadata(scope):
    return f"{date(scope['a']):%d %b %Y} to {date(scope['b']):%d %b %Y %H:%M:%S} IST / Camera ID: {scope['c'] or 'All live cameras'}"


@router.get("/reports/csv")
def csv_report(scope=Depends(period), u=Depends(auth.operator)):
    items = export_data(scope, u, "csv")
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["SafeSight AI", safe(metadata(scope))])
    writer.writerow(
        [
            "Incident ID",
            "Confirmed (IST)",
            "Camera",
            "Worker",
            "Category",
            "Zone",
            "Priority",
            "State",
            "Acknowledged by",
            "Review",
            "Confidence",
            "Source",
            "Media time (seconds)",
        ]
    )
    for row in items:
        writer.writerow([safe(v) for v in row.values()])
    return Response(
        output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="safesight.csv"'},
    )


@router.get("/reports/pdf")
def pdf_report(scope=Depends(period), u=Depends(auth.operator)):
    items = export_data(scope, u, "pdf")
    out = io.BytesIO()
    pdf = Canvas(out, pagesize=(842, 595))
    pdf.setTitle("SafeSight AI incident report")

    def heading():
        pdf.setFillColorRGB(0.06, 0.14, 0.24)
        pdf.rect(0, 495, 842, 100, fill=1, stroke=0)
        pdf.setFillColorRGB(1, 1, 1)
        pdf.setFont("Helvetica-Bold", 19)
        pdf.drawString(32, 557, "SafeSight AI   /   Incident report")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(32, 534, metadata(scope))
        pdf.drawString(
            32,
            514,
            f"{len(items)} system confirmations. Includes rejected cases. For human review.",
        )
        pdf.setFillColorRGB(0.12, 0.2, 0.3)
        pdf.setFont("Helvetica-Bold", 10)
        for x, label in zip(
            columns, ["Confirmed (IST)", "Camera", "Worker", "Category", "Zone", "State", "Review"]
        ):
            pdf.drawString(x, 470, label)
        pdf.drawString(
            32, 22, "SafeSight AI   /   Private workstation   /   Page " + str(pdf.getPageNumber())
        )
        pdf.setFont("Helvetica", 9)

    columns = [32, 144, 256, 302, 402, 524, 665]
    heading()
    y = 447
    for row in items:
        if y < 46:
            pdf.showPage()
            heading()
            y = 447
        for x, field in zip(
            columns,
            ["confirmed", "camera", "track", "category", "zone_name", "state", "disposition"],
        ):
            value = str(row[field] or "Pending")
            if field == "camera" and row["source"] == "file":
                value = "Recording " + value
            pdf.drawString(x, y, value[:19])
        y -= 19
    pdf.save()
    return Response(
        out.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="safesight.pdf"'},
    )
