"""Presentation helpers that keep templates free of numbering logic."""

from dataclasses import dataclass

from django import forms


@dataclass(frozen=True, slots=True)
class FieldRow:
    field: forms.BoundField
    number: int | None
    conditional: bool


def numbered_fields(form: forms.Form) -> list[FieldRow]:
    """Number primary questions in order; follow-up fields stay unnumbered."""
    rows: list[FieldRow] = []
    number = 0
    for field in form:
        conditional = bool(field.field.widget.attrs.get("data-reveal-when"))
        if not conditional:
            number += 1
        rows.append(
            FieldRow(
                field=field,
                number=None if conditional else number,
                conditional=conditional,
            )
        )
    return rows
