"""The invoice as a document: what the client is sent and what an audit sees.

Plain and complete rather than pretty: seller and buyer with their tax ids,
the number and dates, every line with its HSN/SAC and tax, the GST split,
the total in words, and how to pay. A UPI QR when the business has a UPI
id, so the client can pay from their phone.
"""

from io import BytesIO

from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from utils.invoices import IN_STATES, SUPPLY_INTER, SUPPLY_INTRA, SUPPLY_NONE

INK = colors.HexColor('#0F1F1C')
MUTED = colors.HexColor('#5B6B68')
LINE = colors.HexColor('#D9E2E0')
ACCENT = colors.HexColor('#0E7C6B')


def _money(amount, currency):
    # The built-in PDF fonts have no rupee sign, and a box in place of it is
    # worse than "Rs." -- which Indian invoices commonly carry anyway.
    amount = float(amount)
    if currency == 'INR':
        whole, _, frac = f'{abs(amount):.2f}'.partition('.')
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        grouped = ','.join(groups + [tail]) if groups else tail
        return f'{"-" if amount < 0 else ""}Rs. {grouped}.{frac}'
    symbol = {'USD': '$', 'EUR': 'EUR ', 'GBP': 'GBP '}.get(currency, f'{currency} ')
    return f'{symbol}{amount:,.2f}'


def _esc(text):
    return (str(text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('\n', '<br/>'))


def render_invoice_pdf(view):
    """A PDF from utils.invoices.invoice_view. Returns bytes."""
    currency = view['currency']
    indian = currency == 'INR'
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4 if indian else letter,
                            leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f'Invoice {view["number"] or "draft"}', author=view['seller']['name'])
    base = getSampleStyleSheet()
    body = ParagraphStyle('body', parent=base['Normal'], fontName='Helvetica', fontSize=9.5, leading=13, textColor=INK)
    small = ParagraphStyle('small', parent=body, fontSize=8, leading=11, textColor=MUTED)
    label = ParagraphStyle('label', parent=small, fontSize=7, leading=9, textColor=MUTED, spaceAfter=2)
    title = ParagraphStyle('title', parent=body, fontName='Helvetica-Bold', fontSize=20, leading=24)
    bold = ParagraphStyle('bold', parent=body, fontName='Helvetica-Bold')
    right = ParagraphStyle('right', parent=body, alignment=2)
    right_bold = ParagraphStyle('right_bold', parent=bold, alignment=2)

    width = doc.width
    seller, customer = view['seller'], view['customer']
    story = []

    heading = 'TAX INVOICE' if view['supply_type'] != SUPPLY_NONE else 'INVOICE'
    status_note = ''
    if view['status'] == 'draft':
        status_note = 'DRAFT — not yet issued'
    elif view['status'] == 'void':
        status_note = f'VOID — {view.get("void_reason") or ""}'
    elif view['status'] == 'paid':
        status_note = 'PAID'

    head = Table([[
        [Paragraph(_esc(seller['name']), title),
         Paragraph(_esc(seller.get('address') or ''), small),
         Paragraph(f'GSTIN {_esc(seller["tax_id"])}' if seller.get('tax_id') and indian
                   else (f'Tax id {_esc(seller["tax_id"])}' if seller.get('tax_id') else ''), small),
         Paragraph(_esc(seller.get('state') or ''), small)],
        [Paragraph(heading, ParagraphStyle('h', parent=title, alignment=2, fontSize=14, textColor=ACCENT)),
         Paragraph(_esc(view['number'] or 'Draft'), right_bold),
         Paragraph(f'Date {view["issue_date"]}', right),
         Paragraph(f'Due {view["due_date"]}', right),
         Paragraph(_esc(status_note), ParagraphStyle('s', parent=right, textColor=colors.HexColor('#B03A2E')))],
    ]], colWidths=[width * 0.6, width * 0.4])
    head.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                              ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
    story += [head, Spacer(1, 8 * mm)]

    bill_to = [Paragraph('BILL TO', label), Paragraph(_esc(customer['name']), bold)]
    if customer.get('address'):
        bill_to.append(Paragraph(_esc(customer['address']), small))
    if customer.get('tax_id'):
        bill_to.append(Paragraph(f'{"GSTIN" if indian else "Tax id"} {_esc(customer["tax_id"])}', small))
    supply = []
    if view['supply_type'] != SUPPLY_NONE:
        supply = [Paragraph('PLACE OF SUPPLY', label),
                  Paragraph(f'{view["place_of_supply"]} — {_esc(view.get("place_of_supply_name") or IN_STATES.get(view["place_of_supply"], ""))}', body),
                  Paragraph('Intra-state supply (CGST + SGST)' if view['supply_type'] == SUPPLY_INTRA
                            else 'Inter-state supply (IGST)', small)]
    parties = Table([[bill_to, supply]], colWidths=[width * 0.6, width * 0.4])
    parties.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    story += [parties, Spacer(1, 6 * mm)]

    gst = view['supply_type'] != SUPPLY_NONE
    # A GST invoice shows each line's taxable value and the tax on it; the
    # line total including tax is what the summary is for.
    columns = ['#', 'Description'] + (['HSN/SAC'] if gst else []) + ['Qty', 'Rate'] + \
              (['Taxable', 'GST %', 'GST'] if gst else ['Amount'])
    rows = [columns]
    for i, line in enumerate(view['lines'], 1):
        row = [str(i), Paragraph(_esc(line['description']), body)]
        if gst:
            row.append(line.get('hsn_sac') or '')
        row += [f'{line["quantity"]:g}', _money(line['unit_price'], currency)]
        if gst:
            row += [_money(line['taxable_value'], currency), f'{line["tax_rate"]:g}%', _money(line['tax_amount'], currency)]
        else:
            row.append(_money(line['total'], currency))
        rows.append(row)
    if gst:
        fixed = [7 * mm, 16 * mm, 10 * mm, 26 * mm, 28 * mm, 13 * mm, 26 * mm]
        widths = [fixed[0], width - sum(fixed)] + fixed[1:]
    else:
        fixed = [7 * mm, 12 * mm, 30 * mm, 32 * mm]
        widths = [fixed[0], width - sum(fixed)] + fixed[1:]
    lines_table = Table(rows, colWidths=widths, repeatRows=1)
    lines_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('TEXTCOLOR', (0, 0), (-1, 0), MUTED), ('LINEBELOW', (0, 0), (-1, 0), 0.8, INK),
        ('LINEBELOW', (0, 1), (-1, -1), 0.3, LINE), ('ALIGN', (2, 1), (-1, -1), 'RIGHT'),
        ('ALIGN', (2, 0), (-1, 0), 'RIGHT'), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story += [lines_table, Spacer(1, 4 * mm)]

    totals = [['Subtotal', _money(view['subtotal'], currency)]]
    if view['supply_type'] == SUPPLY_INTRA:
        totals += [['CGST', _money(view['cgst'], currency)], ['SGST', _money(view['sgst'], currency)]]
    elif view['supply_type'] == SUPPLY_INTER:
        totals += [['IGST', _money(view['igst'], currency)]]
    totals.append(['Total', _money(view['total'], currency)])
    if view['amount_paid'] or view['tds_withheld']:
        if view['amount_paid']:
            totals.append(['Received', f'- {_money(view["amount_paid"], currency)}'])
        if view['tds_withheld']:
            totals.append(['TDS withheld', f'- {_money(view["tds_withheld"], currency)}'])
        totals.append(['Balance due', _money(view['outstanding'], currency)])
    totals_table = Table(totals, colWidths=[40 * mm, 34 * mm], hAlign='RIGHT')
    totals_table.setStyle(TableStyle([
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'), ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('FONTNAME', (0, len(totals) - 1), (-1, len(totals) - 1), 'Helvetica-Bold'),
        ('LINEABOVE', (0, len(totals) - 1), (-1, len(totals) - 1), 0.8, INK),
        ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story += [totals_table, Spacer(1, 3 * mm), Paragraph(_esc(view['amount_in_words']), small), Spacer(1, 6 * mm)]

    pay = []
    if view.get('upi_link'):
        code = qr.QrCodeWidget(view['upi_link'])
        bounds = code.getBounds()
        size = 28 * mm
        drawing = Drawing(size, size, transform=[size / (bounds[2] - bounds[0]), 0, 0,
                                                  size / (bounds[3] - bounds[1]), 0, 0])
        drawing.add(code)
        pay = [[drawing, [Paragraph('PAY BY UPI', label), Paragraph(_esc(seller['upi_id']), bold),
                          Paragraph('Scan with any UPI app. The amount due is filled in.', small)]]]
        pay_table = Table(pay, colWidths=[32 * mm, width - 32 * mm])
        pay_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
        story += [pay_table, Spacer(1, 4 * mm)]

    if view.get('notes'):
        story += [Paragraph('NOTES', label), Paragraph(_esc(view['notes']), body), Spacer(1, 4 * mm)]
    story.append(Paragraph(f'Issued by {_esc(seller["name"])}. Questions: {_esc(seller.get("email") or "")}', small))

    doc.build(story)
    return buffer.getvalue()
