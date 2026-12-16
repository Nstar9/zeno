import csv
import io
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from utils.team import current_business_id
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from utils.export_helpers import (
    EXPORT_HEADERS,
    ZENO_TEAL,
    ZENO_TEAL_DARK,
    fetch_receipts,
    fetch_user,
    filename_suffix,
    row_values,
    rows_from_receipts,
    summarize_rows,
)
from utils.plan_limits import TAX, tier_required_error

exports_bp = Blueprint('exports', __name__)


def _require_pro_export():
    """Gate the formatted exports (Excel, PDF) behind a paid tier.

    Plain CSV stays free: it is your own data in the dumbest possible
    format, and holding it hostage is the kind of thing that makes people
    distrust a finance product. The Excel workbook and the accountant PDF
    are the ones with work in them, so those are paid.
    """
    user = fetch_user(current_business_id())
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    err = tier_required_error(user, 'Excel & PDF exports', TAX)
    if err:
        return jsonify(err), 403
    return None


def _load_export_data():
    data = request.get_json() or {}
    user_id = current_business_id()
    user = fetch_user(user_id)
    receipts = fetch_receipts(user_id, data)
    if not receipts:
        return None, jsonify({'error': 'No expenses found for the selected filters'}), 404

    rows = rows_from_receipts(receipts)
    summary = summarize_rows(rows)
    return (user, data, rows, summary), None, None


def _excel_styles():
    header_fill = PatternFill(start_color=ZENO_TEAL, end_color=ZENO_TEAL, fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True, size=11)
    title_font = Font(bold=True, size=14, color=ZENO_TEAL_DARK)
    money_fmt = '#,##0.00'
    return header_fill, header_font, title_font, money_fmt


def _write_excel(user, data, rows, summary):
    header_fill, header_font, title_font, money_fmt = _excel_styles()
    wb = Workbook()

    # --- Sheet 1: Expenses ---
    ws = wb.active
    ws.title = 'Expenses'
    ws.append(EXPORT_HEADERS)
    for col in range(1, len(EXPORT_HEADERS) + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for row in rows:
        ws.append(row_values(row))

    for r in range(2, len(rows) + 2):
        ws.cell(row=r, column=3).number_format = money_fmt
        ws.cell(row=r, column=8).number_format = money_fmt

    ws.auto_filter.ref = f'A1:{get_column_letter(len(EXPORT_HEADERS))}{len(rows) + 1}'
    ws.freeze_panes = 'A2'

    widths = [12, 28, 12, 8, 22, 14, 26, 14, 11, 12, 9, 32, 36, 38]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # --- Sheet 2: Summary ---
    summary_ws = wb.create_sheet('Summary')
    summary_ws['A1'] = 'Zeno Expense Report'
    summary_ws['A1'].font = title_font
    summary_ws['A3'] = 'Prepared for'
    summary_ws['B3'] = user.full_name or user.email
    summary_ws['A4'] = 'Generated'
    summary_ws['B4'] = datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')
    if data.get('date_from') or data.get('date_to'):
        summary_ws['A5'] = 'Period'
        summary_ws['B5'] = f"{data.get('date_from') or '…'} to {data.get('date_to') or '…'}"

    summary_ws['A7'] = 'Total expenses'
    summary_ws['B7'] = summary['total_spent']
    summary_ws['B7'].number_format = money_fmt
    summary_ws['A8'] = 'Est. deductible (Schedule C)'
    summary_ws['B8'] = summary['total_deductible']
    summary_ws['B8'].number_format = money_fmt
    summary_ws['A9'] = 'Receipt count'
    summary_ws['B9'] = summary['receipt_count']

    cat_row = 11
    summary_ws.cell(row=cat_row, column=1, value='Category breakdown').font = Font(bold=True)
    cat_headers = ['Category', 'Schedule C Line', 'Count', 'Spent', 'Est. Deductible']
    for col, header in enumerate(cat_headers, 1):
        cell = summary_ws.cell(row=cat_row + 1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
    data_row = cat_row + 2
    for cat in summary['category_summary']:
        summary_ws.cell(row=data_row, column=1, value=cat['category'])
        summary_ws.cell(row=data_row, column=2, value=cat['schedule_c_line'])
        summary_ws.cell(row=data_row, column=3, value=cat['count'])
        summary_ws.cell(row=data_row, column=4, value=cat['spent']).number_format = money_fmt
        summary_ws.cell(row=data_row, column=5, value=cat['deductible']).number_format = money_fmt
        data_row += 1

    summary_ws.cell(row=data_row + 1, column=1, value=(
        'Planning estimate only — not tax advice. Confirm with your tax professional.'
    ))
    summary_ws.column_dimensions['A'].width = 28
    summary_ws.column_dimensions['B'].width = 36

    # --- Sheet 3: Schedule C ---
    sc_ws = wb.create_sheet('Schedule C')
    sc_ws.append(['Schedule C Line', 'Category', 'Count', 'Spent', 'Est. Deductible'])
    for col in range(1, 6):
        cell = sc_ws.cell(row=1, column=col)
        cell.fill = header_fill
        cell.font = header_font
    for item in summary['schedule_c_summary']:
        sc_ws.append([
            item['line'],
            item['label'],
            item['count'],
            item['spent'],
            item['deductible'],
        ])
    for r in range(2, sc_ws.max_row + 1):
        sc_ws.cell(row=r, column=4).number_format = money_fmt
        sc_ws.cell(row=r, column=5).number_format = money_fmt
    for i, w in enumerate([16, 32, 8, 14, 16], 1):
        sc_ws.column_dimensions[get_column_letter(i)].width = w

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def _write_csv(rows, summary):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['# Zeno Expense Export'])
    writer.writerow(['# Generated', datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')])
    writer.writerow(['# Total expenses', summary['total_spent']])
    writer.writerow(['# Est. deductible', summary['total_deductible']])
    writer.writerow(['# Receipt count', summary['receipt_count']])
    writer.writerow([])
    writer.writerow(EXPORT_HEADERS)
    for row in rows:
        writer.writerow(row_values(row))
    writer.writerow([])
    writer.writerow(['TOTAL', '', summary['total_spent'], '', '', '', '', summary['total_deductible']])

    # UTF-8 BOM helps Excel open special characters correctly on Windows.
    output_bytes = io.BytesIO()
    output_bytes.write('\ufeff'.encode('utf-8'))
    output_bytes.write(output.getvalue().encode('utf-8'))
    output_bytes.seek(0)
    return output_bytes


def _fmt_money(amount, currency='USD'):
    symbol = {'USD': '$', 'EUR': '€', 'GBP': '£', 'INR': '₹', 'CAD': 'C$', 'AUD': 'A$'}.get(currency, currency + ' ')
    return f'{symbol}{amount:,.2f}'


def _write_pdf(user, data, rows, summary):
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=landscape(letter),
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ZenoTitle',
        parent=styles['Title'],
        fontSize=18,
        textColor=colors.HexColor(f'#{ZENO_TEAL_DARK}'),
        spaceAfter=6,
    )
    sub_style = ParagraphStyle('ZenoSub', parent=styles['Normal'], fontSize=10, textColor=colors.grey)
    elements = []

    elements.append(Paragraph('<b>Zeno Expense Report</b>', title_style))
    who = user.full_name or user.email
    period = ''
    if data.get('date_from') or data.get('date_to'):
        period = f" · Period: {data.get('date_from') or '…'} to {data.get('date_to') or '…'}"
    elements.append(Paragraph(
        f'Prepared for <b>{who}</b> · Generated {datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")}{period}',
        sub_style,
    ))
    elements.append(Spacer(1, 0.15 * inch))

    kpi_data = [
        ['Receipts', 'Total spent', 'Est. deductible'],
        [
            str(summary['receipt_count']),
            _fmt_money(summary['total_spent']),
            _fmt_money(summary['total_deductible']),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[2.2 * inch, 2.5 * inch, 2.5 * inch])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f'#{ZENO_TEAL}')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 12),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#E0E0E0')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(kpi_table)
    elements.append(Spacer(1, 0.2 * inch))

    if summary['category_summary']:
        elements.append(Paragraph('<b>By category</b>', styles['Heading3']))
        cat_data = [['Category', 'Sch. C', 'Count', 'Spent', 'Deductible']]
        for cat in summary['category_summary'][:10]:
            cat_data.append([
                cat['category'][:28],
                cat['schedule_c_line'],
                str(cat['count']),
                _fmt_money(cat['spent']),
                _fmt_money(cat['deductible']),
            ])
        cat_table = Table(cat_data, colWidths=[2.4 * inch, 0.7 * inch, 0.6 * inch, 1.2 * inch, 1.2 * inch])
        cat_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F3F7F6')),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
            ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#E8E8E8')),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(cat_table)
        elements.append(Spacer(1, 0.2 * inch))

    elements.append(Paragraph('<b>Expense detail</b>', styles['Heading3']))
    detail_headers = ['Date', 'Vendor', 'Amount', 'Category', 'Sch. C', 'Deductible', 'Verified']
    detail_data = [detail_headers]
    for row in rows:
        detail_data.append([
            row['date'],
            (row['vendor'] or '—')[:32],
            _fmt_money(row['amount'], row['currency']),
            (row['category'] or '—')[:22],
            row['schedule_c_line'],
            _fmt_money(row['deductible_amount'], row['currency']),
            row['verified'],
        ])

    detail_table = Table(
        detail_data,
        colWidths=[0.85 * inch, 2.3 * inch, 1.0 * inch, 1.5 * inch, 0.65 * inch, 1.0 * inch, 0.65 * inch],
        repeatRows=1,
    )
    detail_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f'#{ZENO_TEAL}')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
        ('ALIGN', (5, 1), (5, -1), 'RIGHT'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#FAFBFB')]),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#E8E8E8')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(detail_table)

    elements.append(Spacer(1, 0.15 * inch))
    elements.append(Paragraph(
        '<i>Schedule C mapping and deductible amounts are planning estimates, not tax advice. '
        'Receipt images are available via signed links in the Excel/CSV export. '
        'Generated by Zeno (zeno.example.com).</i>',
        ParagraphStyle('Disclaimer', parent=styles['Normal'], fontSize=7.5, textColor=colors.grey),
    ))

    doc.build(elements)
    output.seek(0)
    return output


@exports_bp.route('/excel', methods=['POST'])
@jwt_required()
def export_excel():
    try:
        blocked = _require_pro_export()
        if blocked:
            return blocked

        payload, err_resp, err_code = _load_export_data()
        if err_resp:
            return err_resp, err_code

        user, data, rows, summary = payload
        output = _write_excel(user, data, rows, summary)
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename_suffix(data, 'xlsx'),
        )
    except Exception as e:
        return jsonify({'error': 'Export failed', 'message': str(e)}), 500


@exports_bp.route('/csv', methods=['POST'])
@jwt_required()
def export_csv():
    try:
        # Free on every plan — see _require_pro_export.
        if not fetch_user(current_business_id()):
            return jsonify({'error': 'Unauthorized'}), 401

        payload, err_resp, err_code = _load_export_data()
        if err_resp:
            return err_resp, err_code

        _user, data, rows, summary = payload
        output = _write_csv(rows, summary)
        return send_file(
            output,
            mimetype='text/csv; charset=utf-8',
            as_attachment=True,
            download_name=filename_suffix(data, 'csv'),
        )
    except Exception as e:
        return jsonify({'error': 'Export failed', 'message': str(e)}), 500


@exports_bp.route('/pdf', methods=['POST'])
@jwt_required()
def export_pdf():
    try:
        blocked = _require_pro_export()
        if blocked:
            return blocked

        payload, err_resp, err_code = _load_export_data()
        if err_resp:
            return err_resp, err_code

        user, data, rows, summary = payload
        output = _write_pdf(user, data, rows, summary)
        return send_file(
            output,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename_suffix(data, 'pdf'),
        )
    except Exception as e:
        return jsonify({'error': 'Export failed', 'message': str(e)}), 500


@exports_bp.route('/accountant-package', methods=['POST', 'GET'])
@jwt_required()
def export_accountant_package():
    """The year-end workbook an accountant can work from.

    Unlike the general export, this is scoped to a tax year and includes
    income, Schedule C line totals, and everything still unresolved -- the
    parts an expense-only export leaves an accountant to chase by email.
    """
    from utils.accountant_package import build_accountant_package

    try:
        user = fetch_user(current_business_id())
        if not user:
            return jsonify({'error': 'Unauthorized'}), 401

        err = tier_required_error(user, 'The accountant package', TAX)
        if err:
            return jsonify(err), 403

        payload = request.get_json(silent=True) or {}
        raw_year = payload.get('year') or request.args.get('year') or datetime.utcnow().year
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid year'}), 400

        stream = build_accountant_package(user, year)
        return send_file(
            stream,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'zeno-accountant-package-{year}.xlsx',
        )
    except Exception as e:
        return jsonify({'error': 'Export failed', 'message': str(e)}), 500
