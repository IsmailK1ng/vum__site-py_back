"""Счёт и спецификация дилерского магазина в Word (.docx) и Excel (.xlsx).

Модуль только рисует файл по готовому словарю данных (его собирают вьюхи
из тех же позиций, что показывает HTML-страница), к БД и request не обращается.

Словарь счёта (invoice_doc):
    title, supplier, buyer, contract, rows[{n, name, code, qty, unit, price, sum}],
    total, summary, words, signatures[(должность, ФИО)]
Словарь спецификации (spec_doc):
    title, subtitle, place, date_line, intro, rows[{n, name, code, qty,
    price_without_vat, price, sum}], total_qty, total, seller, buyer
Деньги — Decimal (в Excel остаются числами, чтобы их можно было считать),
price_without_vat может быть None (заказы до введения НДС) → «—».
"""
from io import BytesIO
from textwrap import wrap

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

from main.utils.invoice_format import format_spec_amount, format_uzs

DOCX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
XLSX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

FONT = 'Times New Roman'
LEFT, CENTER, RIGHT = WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT


# ============================== Word ==============================

def _new_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(15)
    section.top_margin, section.bottom_margin = Mm(14), Mm(16)

    normal = doc.styles['Normal']
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    normal.paragraph_format.space_after = Pt(4)

    _page_number_footer(section)
    return doc


def _add_field(paragraph, instruction):
    """Поле Word (PAGE / NUMPAGES) — пересчитывается самим Word."""
    run = paragraph.add_run()
    for kind, text in (('begin', None), (None, instruction), ('separate', None), (None, '1'), ('end', None)):
        if kind:
            el = OxmlElement('w:fldChar')
            el.set(qn('w:fldCharType'), kind)
        elif text == instruction:
            el = OxmlElement('w:instrText')
            el.set(qn('xml:space'), 'preserve')
            el.text = f' {instruction} '
        else:
            el = OxmlElement('w:t')
            el.text = text
        run._r.append(el)
    run.font.size = Pt(9)


def _page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = RIGHT
    p.add_run('Стр. ').font.size = Pt(9)
    _add_field(p, 'PAGE')
    p.add_run(' из ').font.size = Pt(9)
    _add_field(p, 'NUMPAGES')


def _paragraph(doc, text='', bold=False, size=None, align=LEFT, after=None, italic=False):
    p = doc.add_paragraph()
    p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text)
    run.bold, run.italic = bold, italic
    if size:
        run.font.size = Pt(size)
    return p


def _label_value(doc, label, value):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.add_run(f'{label} ').bold = True
    p.add_run(value)


def _set_cell(cell, text, bold=False, align=LEFT, size=10):
    cell.text = ''
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)


def _grid_table(doc, headers, rows, widths_mm, aligns):
    """Таблица с рамками: шапка повторяется на каждом листе, строки не рвутся."""
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    def fix_row(row, is_header=False):
        props = row._tr.get_or_add_trPr()
        cant_split = OxmlElement('w:cantSplit')
        props.append(cant_split)
        if is_header:
            header = OxmlElement('w:tblHeader')
            header.set(qn('w:val'), 'true')
            props.append(header)
        for cell, width in zip(row.cells, widths_mm):
            cell.width = Mm(width)

    for cell, title in zip(table.rows[0].cells, headers):
        _set_cell(cell, title, bold=True, align=CENTER)
    fix_row(table.rows[0], is_header=True)

    for values in rows:
        row = table.add_row()
        for cell, value, align in zip(row.cells, values, aligns):
            _set_cell(cell, value, align=align)
        fix_row(row)
    return table


def _docx_bytes(doc):
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def invoice_docx(d):
    doc = _new_document()
    _paragraph(doc, d['title'], bold=True, size=14, align=CENTER, after=10)

    _label_value(doc, 'Поставщик:', d['supplier'])
    _label_value(doc, 'Покупатель:', d['buyer'])
    _label_value(doc, '№ договор:', d['contract'])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    rows = [
        (r['n'], r['name'], r['code'] or '—', r['qty'], r['unit'], format_uzs(r['price']), format_uzs(r['sum']))
        for r in d['rows']
    ]
    _grid_table(
        doc, ('№', 'Товары (работы, услуги)', 'Код детали', 'Кол-во', 'Ед.', 'Цена', 'Сумма'), rows,
        widths_mm=(9, 57, 32, 16, 10, 27, 29), aligns=(CENTER, LEFT, LEFT, CENTER, CENTER, RIGHT, RIGHT),
    )

    _paragraph(doc, f'Итого: {format_uzs(d["total"])}', bold=True, align=RIGHT, after=6).paragraph_format.space_before = Pt(8)
    _paragraph(doc, d['summary'], after=2)
    _paragraph(doc, d['words'], bold=True, after=18)
    for position, name in d['signatures']:
        _paragraph(doc, f'{position}  ______________________  {name}', after=14)
    return _docx_bytes(doc)


def spec_docx(d):
    doc = _new_document()
    _paragraph(doc, d['title'], bold=True, size=14, align=CENTER, after=2)
    _paragraph(doc, d['subtitle'], align=CENTER, after=10)

    place = doc.add_table(rows=1, cols=2)
    _set_cell(place.rows[0].cells[0], d['place'], size=11)
    _set_cell(place.rows[0].cells[1], d['date_line'], align=RIGHT, size=11)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    _paragraph(doc, d['intro'], after=8)

    rows = [
        (r['n'], r['name'], r['code'] or '—', r['qty'],
         format_spec_amount(r['price_without_vat']), format_spec_amount(r['price']), format_spec_amount(r['sum']))
        for r in d['rows']
    ]
    rows.append(('', 'Итого:', '', d['total_qty'], '', '', format_spec_amount(d['total'])))
    table = _grid_table(
        doc,
        ('№', 'Наименование материальных ценностей', 'Код детали', 'Кол-во',
         'Цена без НДС', 'Стоимость сум с НДС', 'Общая цена с НДС'),
        rows, widths_mm=(9, 56, 28, 14, 24, 24, 25),
        aligns=(CENTER, LEFT, LEFT, CENTER, RIGHT, RIGHT, RIGHT),
    )
    for cell in table.rows[-1].cells:                       # строка «Итого» жирным
        for run in cell.paragraphs[0].runs:
            run.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)
    signs = doc.add_table(rows=1, cols=2)
    for cell, (role, who) in zip(signs.rows[0].cells, (('Продавец:', d['seller']), ('Покупатель:', d['buyer']))):
        cell.text = ''
        p = cell.paragraphs[0]
        p.alignment = CENTER
        p.add_run(role).bold = True
        p.add_run().add_break()
        p.add_run(who).bold = True
    return _docx_bytes(doc)


# ============================== Excel ==============================

_THIN = Side(style='thin')
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_MONEY = '#,##0.00'
_MONEY_SPEC = '#,##0.##'


def _sheet(title):
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    return wb, ws


def _widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w


def _line(ws, row, text, last_col, bold=False, size=11, align='left', height=None, wrap=False):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last_col)
    cell = ws.cell(row=row, column=1, value=text)
    cell.font = Font(name='Times New Roman', bold=bold, size=size)
    cell.alignment = Alignment(horizontal=align, vertical='center', wrap_text=wrap)
    if height:
        ws.row_dimensions[row].height = height


def _table_header(ws, row, headers):
    for col, title in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=title)
        cell.font = Font(name='Times New Roman', bold=True, size=10)
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = _BORDER
    ws.row_dimensions[row].height = 32
    ws.print_title_rows = f'{row}:{row}'                    # шапка на каждом листе при печати


def _table_row(ws, row, values, money_cols=(), center_cols=(), money_format=_MONEY, bold=False):
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row=row, column=col, value=value)
        cell.border = _BORDER
        cell.font = Font(name='Times New Roman', size=10, bold=bold)
        horizontal = 'right' if col in money_cols else 'center' if col in center_cols else 'left'
        cell.alignment = Alignment(horizontal=horizontal, vertical='top', wrap_text=True)
        if col in money_cols and value is not None and not isinstance(value, str):
            cell.number_format = money_format


def _xlsx_bytes(wb):
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def invoice_xlsx(d):
    wb, ws = _sheet('Счёт')
    _widths(ws, (6, 46, 23, 9, 6, 17, 19))
    _line(ws, 1, d['title'], 7, bold=True, size=14, align='center', height=34, wrap=True)
    _line(ws, 3, f'Поставщик: {d["supplier"]}', 7)
    _line(ws, 4, f'Покупатель: {d["buyer"]}', 7)
    _line(ws, 5, f'№ договор: {d["contract"]}', 7)

    _table_header(ws, 7, ('№', 'Товары (работы, услуги)', 'Код детали', 'Кол-во', 'Ед.', 'Цена', 'Сумма'))
    row = 8
    for r in d['rows']:
        _table_row(ws, row, (r['n'], r['name'], r['code'] or '—', r['qty'], r['unit'], r['price'], r['sum']),
                   money_cols=(6, 7), center_cols=(1, 4, 5))
        # Высоту задаём сами: автоподбор Excel прижимает вторую строку к рамке
        lines = max(len(wrap(r['name'], 42)), len(wrap(r['code'], 20)), 1)
        ws.row_dimensions[row].height = 13 * lines + 4
        row += 1

    ws.cell(row=row, column=6, value='Итого:').font = Font(name='Times New Roman', bold=True)
    ws.cell(row=row, column=6).alignment = Alignment(horizontal='right')
    total = ws.cell(row=row, column=7, value=d['total'])
    total.font = Font(name='Times New Roman', bold=True)
    total.number_format = _MONEY
    _line(ws, row + 2, d['summary'], 7)
    _line(ws, row + 3, d['words'], 7, bold=True)
    for i, (position, name) in enumerate(d['signatures']):
        _line(ws, row + 5 + i * 2, f'{position}  ______________________  {name}', 7)
    return _xlsx_bytes(wb)


def spec_xlsx(d):
    wb, ws = _sheet('Спецификация')
    _widths(ws, (6, 44, 22, 9, 17, 19, 19))
    _line(ws, 1, d['title'], 7, bold=True, size=14, align='center', height=24)
    _line(ws, 2, d['subtitle'], 7, align='center')
    ws.cell(row=4, column=1, value=d['place']).font = Font(name='Times New Roman')
    ws.merge_cells('F4:G4')
    ws['F4'] = d['date_line']
    ws['F4'].font = Font(name='Times New Roman')
    ws['F4'].alignment = Alignment(horizontal='right')
    _line(ws, 6, d['intro'], 7, wrap=True, height=34)

    _table_header(ws, 8, ('№', 'Наименование материальных ценностей', 'Код детали', 'Кол-во',
                          'Цена без НДС', 'Стоимость сум с НДС', 'Общая цена с НДС'))
    row = 9
    for r in d['rows']:
        # у заказов до введения НДС цены без НДС нет → «—» текстом
        no_vat = r['price_without_vat'] if r['price_without_vat'] is not None else '—'
        _table_row(ws, row, (r['n'], r['name'], r['code'] or '—', r['qty'], no_vat, r['price'], r['sum']),
                   money_cols=(5, 6, 7), center_cols=(1, 4), money_format=_MONEY_SPEC)
        row += 1
    _table_row(ws, row, ('', 'Итого:', '', d['total_qty'], '', '', d['total']),
               money_cols=(5, 6, 7), center_cols=(4,), money_format=_MONEY_SPEC, bold=True)

    ws.merge_cells(start_row=row + 3, start_column=1, end_row=row + 3, end_column=3)
    ws.merge_cells(start_row=row + 3, start_column=5, end_row=row + 3, end_column=7)
    for col, text in ((1, f'Продавец:\n{d["seller"]}'), (5, f'Покупатель:\n{d["buyer"]}')):
        cell = ws.cell(row=row + 3, column=col, value=text)
        cell.font = Font(name='Times New Roman', bold=True)
        cell.alignment = Alignment(horizontal='center', vertical='top', wrap_text=True)
    ws.row_dimensions[row + 3].height = 48
    return _xlsx_bytes(wb)
