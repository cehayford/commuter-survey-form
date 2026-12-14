import csv
from io import BytesIO

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

BASE_HEADERS = ["id", "submitted_at", "started_at", "entry", "enumerator", "location"]
FORMULA_PREFIXES = ("=", "+", "-", "@")


def _cell(value):
    if isinstance(value, (list, tuple)):
        return "; ".join(str(item) for item in value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return ""
    return value


def _safe_cell(value):
    value = _cell(value)
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def _table(queryset):
    rows = list(queryset.order_by("pk"))
    answer_keys = sorted({key for row in rows for key in row.answers})
    headers = BASE_HEADERS + answer_keys
    data = [
        [
            row.pk,
            row.submitted_at.isoformat(),
            row.started_at.isoformat() if row.started_at else "",
            row.entry,
            row.enumerator,
            row.location,
        ]
        + [_safe_cell(row.answers.get(key, "")) for key in answer_keys]
        for row in rows
    ]
    return headers, data


def responses_csv(queryset, filename="rash-ride-responses.csv"):
    """Build a CSV download with one row per response and one column per answer."""
    headers, rows = _table(queryset)

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response


def responses_xlsx(queryset, filename="rash-ride-responses.xlsx"):
    """Build an Excel workbook with one row per response and one column per answer."""
    headers, rows = _table(queryset)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Responses"
    sheet.append(headers)
    for row in rows:
        sheet.append(row)

    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="155EEF")

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    for index, column in enumerate(sheet.iter_cols(), start=1):
        width = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[get_column_letter(index)].width = min(max(width + 2, 10), 45)

    stream = BytesIO()
    workbook.save(stream)

    response = HttpResponse(
        stream.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
