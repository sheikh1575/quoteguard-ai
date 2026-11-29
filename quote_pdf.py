"""QuoteGuard AI - build the customer's PDF quotation."""

import os
import re
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
)

from database import db_session, init_db

QUOTES_DIR = Path(__file__).resolve().parent / "quotes"
NAVY = colors.HexColor("#17365D")
LIGHT = colors.HexColor("#EAF0F6")


class QuoteDetailsMissing(ValueError):
    """The quotation has no saved business/customer details and none were given."""


def pdf_path_for_job(job_id):
    """Where the PDF for this job is (or will be) saved."""
    return str(QUOTES_DIR / f"quotation_job_{job_id}.pdf")


def _text(value):
    """Make user text safe for ReportLab's mini-HTML and keep line breaks."""
    return escape(str(value or "")).replace("\r\n", "\n").replace("\n", "<br/>")


def _parse_timestamp(value):
    if isinstance(value, datetime):
        return value
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), pattern)
        except ValueError:
            continue
    return None


def _long_date(value):
    parsed = _parse_timestamp(value) or datetime.combine(date.today(), datetime.min.time())
    return f"{parsed.day} {parsed:%B %Y}"


def _expiry_date(created, validity):
    """'14 days' / '2 weeks' -> a calendar date. Anything else -> None."""
    match = re.fullmatch(r"\s*(\d+)\s*(day|days|week|weeks)\s*", validity or "", re.I)
    if not match:
        return None
    amount = int(match.group(1))
    if match.group(2).lower().startswith("week"):
        amount *= 7
    start = _parse_timestamp(created) or datetime.today()
    return _long_date(start + timedelta(days=amount))


def _save_details(connection, job_id, company, client, client_address, contact, validity):
    connection.execute("""
        UPDATE quotes
        SET company = ?, client = ?, client_address = ?, contact = ?, validity = ?
        WHERE job_id = ?
    """, (company, client, client_address, contact, validity, job_id))


def generate_pdf(
    job_id,
    company=None,
    client=None,
    client_address=None,
    contact=None,
    validity=None
):
    """Create (or recreate) the PDF for a job's saved quotation. Returns its path.

    Pass company/client/etc. to set the details; they are saved with the
    quotation. Pass nothing to reuse the details saved last time. The price is
    never recalculated here, only the document is rebuilt.
    """
    init_db()

    with db_session() as connection:

        quote = connection.execute("""
            SELECT q.id AS quote_id, q.selling_price, q.created_at,
                   q.company, q.client, q.client_address, q.contact, q.validity,
                   j.trade, j.description
            FROM quotes q
            JOIN jobs j ON j.id = q.job_id
            WHERE q.job_id = ?
        """, (job_id,)).fetchone()

        if quote is None:
            raise ValueError(
                f"No saved quotation found for job #{job_id}. "
                "Generate the quotation first."
            )

        if company is None and client is None:
            company, client = quote["company"], quote["client"]
            client_address = quote["client_address"]
            contact = quote["contact"]
            validity = quote["validity"]

        company = (company or "").strip()
        client = (client or "").strip()
        client_address = (client_address or "").strip()
        contact = (contact or "").strip()
        validity = (validity or "").strip() or "14 days"

        if not company or not client:
            raise QuoteDetailsMissing(
                "Business name and customer name are required to create the PDF."
            )

        # Saved before the PDF is built, so a failure can be retried without
        # typing everything in again.
        _save_details(connection, job_id, company, client, client_address, contact, validity)

        materials = connection.execute("""
            SELECT COALESCE(ji.item_name, i.name) AS name,
                   ji.quantity,
                   COALESCE(ji.item_unit, i.unit) AS unit
            FROM job_items ji
            LEFT JOIN items i ON i.id = ji.item_id
            WHERE ji.job_id = ?
            ORDER BY ji.id
        """, (job_id,)).fetchall()

    quote_number = f"QG-{quote['quote_id']:04d}"
    expires = _expiry_date(quote["created_at"], validity)

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "QuoteTitle", parent=styles["Title"], alignment=TA_CENTER,
        textColor=NAVY, fontSize=22, spaceAfter=8
    )
    heading_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], textColor=NAVY,
        spaceBefore=12, spaceAfter=6
    )
    cell = ParagraphStyle("Cell", parent=styles["BodyText"], fontSize=10, leading=13)
    label_cell = ParagraphStyle(
        "LabelCell", parent=cell, fontName="Helvetica-Bold", textColor=NAVY
    )
    header_cell = ParagraphStyle(
        "HeaderCell", parent=cell, fontName="Helvetica-Bold", textColor=colors.white
    )
    price_cell = ParagraphStyle(
        "PriceCell", parent=cell, fontName="Helvetica-Bold", fontSize=13,
        leading=16, textColor=NAVY
    )
    price_value = ParagraphStyle("PriceValue", parent=price_cell, alignment=2)

    story = [
        Paragraph("QUOTEGUARD", title_style),
        Paragraph("CUSTOMER QUOTATION", styles["Heading2"]),
        Spacer(1, 12),
    ]

    details = [
        ("Contractor", company),
        ("Customer", client),
        ("Customer address", client_address or "Not provided"),
        ("Contact", contact or "Not provided"),
        ("Quotation number", quote_number),
        ("Date", _long_date(quote["created_at"])),
    ]
    if expires:
        details.append(("Valid until", expires))
    details.append(("Trade", (quote["trade"] or "").title()))

    details_table = Table(
        [[Paragraph(_text(k), label_cell), Paragraph(_text(v), cell)] for k, v in details],
        colWidths=[45 * mm, 125 * mm],
    )
    details_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(details_table)

    story.append(Paragraph("PROJECT DESCRIPTION", heading_style))
    story.append(Paragraph(
        _text(quote["description"] or "No description provided."), styles["BodyText"]
    ))

    story.append(Paragraph("MATERIALS INCLUDED", heading_style))

    material_data = [[
        Paragraph("Material", header_cell),
        Paragraph("Quantity", header_cell),
        Paragraph("Unit", header_cell),
    ]]
    for row in materials:
        material_data.append([
            Paragraph(_text(row["name"]), cell),
            Paragraph(f"{row['quantity']:g}", cell),
            Paragraph(_text(row["unit"]), cell),
        ])
    if not materials:
        material_data.append([
            Paragraph("No materials listed", cell),
            Paragraph("-", cell),
            Paragraph("-", cell),
        ])

    material_table = Table(
        material_data, colWidths=[90 * mm, 35 * mm, 45 * mm], repeatRows=1
    )
    material_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(material_table)

    story.append(Paragraph("QUOTED PRICE", heading_style))

    price_table = Table(
        [[Paragraph("Total project price", price_cell),
          Paragraph(f"{quote['selling_price']:,.2f}", price_value)]],
        colWidths=[110 * mm, 60 * mm],
    )
    price_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("PADDING", (0, 0), (-1, -1), 12),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(price_table)

    story.append(Spacer(1, 15))
    story.append(Paragraph(
        f"This quotation is valid for {_text(validity)}.", styles["BodyText"]
    ))
    story.append(Spacer(1, 25))
    story.append(Paragraph("Thank you for your business.", styles["BodyText"]))

    # Build to a temporary file first, so a failure never leaves a broken or
    # half-written PDF in place of a good one.
    QUOTES_DIR.mkdir(exist_ok=True)
    filepath = pdf_path_for_job(job_id)
    handle, temp_path = tempfile.mkstemp(suffix=".tmp", dir=QUOTES_DIR)
    os.close(handle)

    try:
        document = SimpleDocTemplate(
            temp_path, pagesize=A4,
            rightMargin=20 * mm, leftMargin=20 * mm,
            topMargin=20 * mm, bottomMargin=20 * mm,
            title=f"Quotation {quote_number}",
        )
        document.build(story)
        os.replace(temp_path, filepath)
    except Exception:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise

    return filepath


if __name__ == "__main__":
    print("\n===== QUOTEGUARD PDF QUOTATION =====")

    try:
        job_id = int(input("Enter the job ID: "))
    except ValueError:
        print("Please enter a valid job ID.")
        raise SystemExit(1)

    if job_id <= 0:
        print("Enter a valid job ID.")
        raise SystemExit(1)

    try:
        reuse = input("Reuse the customer details saved earlier, if any? (yes/no): ").strip().lower()
        if reuse == "yes":
            path = generate_pdf(job_id)
        else:
            path = generate_pdf(
                job_id,
                company=input("Contractor/business name: "),
                client=input("Customer name: "),
                client_address=input("Customer address (optional): "),
                contact=input("Business contact details (optional): "),
                validity=input("Quote validity (e.g. 14 days): "),
            )
        print(f"\nPDF quotation created successfully: {path}")
    except ValueError as error:
        print(f"\nCould not create the PDF: {error}")
        raise SystemExit(1)