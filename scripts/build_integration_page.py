"""Builds docs/integration_design.pdf (needs: pip install reportlab, and the diagram PNG)."""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Table

from app.config import ROOT

styles = getSampleStyleSheet()
body = styles["BodyText"]
body.fontSize, body.leading = 8.5, 10.5


def table(rows, widths):
    t = Table([[Paragraph(c, body) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4fb"))])
    return t


def main():
    png = ROOT / "docs" / "integration_diagram.png"
    w, h = ImageReader(str(png)).getSize()
    story = [
        Paragraph("Integration design: voice agent + existing booking platform", styles["Title"]),
        Paragraph("Proposed design, not implemented. Endpoint names are assumptions to agree with the platform team.", body),
        Image(str(png), width=min(182 * mm, 84 * mm * w / h), height=min(84 * mm, 182 * mm * h / w)),
        Paragraph("APIs and webhooks", styles["Heading3"]),
        table([["Direction", "Call", "Purpose"],
               ["Platform to us", "POST /webhooks/bookings (HMAC signed, event_id)", "New, changed or cancelled bookings"],
               ["Us to platform", "GET /bookings?date=, GET /technicians/availability", "Evening load and reconciliation"],
               ["Us to platform", "PATCH /bookings/{id}", "Confirm, cancel or move; 409 if stale or slot taken"],
               ["Us to platform", "POST /handoffs", "Urgent or unclear case for operations"],
               ["Telephony to us", "POST /webhooks/call-status, /webhooks/gather", "Answered, no answer, key or speech"]],
              [30, 82, 70]),
        Paragraph("Database tables", styles["Heading3"]),
        table([["Store", "Tables / collections"],
               ["Platform (stays the system of record)", "bookings, customers, technicians, availability"],
               ["Our PostgreSQL", "customers (DNC flag), visits, schedule (unique technician+date+slot), waiting_list, "
                "call_responses; new for production: external_ids, webhook_events (unique event_id), outbox"],
               ["Our MongoDB", "transcripts, extractions, decisions (human queue)"]], [52, 130]),
        Paragraph("Failure handling", styles["Heading3"]),
        table([["Failure", "Handling"],
               ["Duplicate or late webhook", "Ignore repeated event_id; compare booking version before applying"],
               ["Platform API down", "Write change to outbox in the same DB transaction; retry with backoff; "
                "after 5 tries alert operations (dead letter)"],
               ["Slot taken on the platform", "409: do not overwrite, keep the old booking and hand off"],
               ["Telephony down / no answer", "Bounded redials inside calling hours; then manual call list"],
               ["Model timeout or bad JSON", "Retry, then human review; safety and do-not-call rules run without the model"],
               ["Missed webhooks", "Nightly reconciliation of tomorrow's bookings before calls start"],
               ["Our database down", "Stop dialling; never make a call whose result cannot be saved"]], [52, 130]),
        Paragraph("Before real calls: recorded consent, do-not-call sync both ways, calling-hour limits, "
                  "encryption, restricted access and a retention period for transcripts.", body),
    ]
    doc = SimpleDocTemplate(str(ROOT / "docs" / "integration_design.pdf"), pagesize=A4, leftMargin=14 * mm,
                            rightMargin=14 * mm, topMargin=10 * mm, bottomMargin=10 * mm)
    doc.build(story)


if __name__ == "__main__":
    main()
