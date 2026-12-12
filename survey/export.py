import csv

from django.http import HttpResponse


def _cell(value):
    if isinstance(value, (list, tuple)):
        return "; ".join(str(item) for item in value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    return value


def responses_csv(queryset, filename="rash-ride-responses.csv"):
    """Build a CSV download with one row per response and one column per answer."""
    rows = list(queryset.order_by("pk"))
    answer_keys = sorted({key for row in rows for key in row.answers})

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(["id", "submitted_at", "started_at", "entry", "enumerator", "location"] + answer_keys)
    for row in rows:
        writer.writerow(
            [row.pk, row.submitted_at.isoformat(),
             row.started_at.isoformat() if row.started_at else "",
             row.entry, row.enumerator, row.location]
            + [_cell(row.answers.get(key, "")) for key in answer_keys]
        )
    return response
