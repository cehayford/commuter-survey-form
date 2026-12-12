from django import template
from django import forms

register = template.Library()

WIDGETS = (
    (forms.CheckboxSelectMultiple, "checkboxselectmultiple"),
    (forms.RadioSelect, "radioselect"),
    (forms.CheckboxInput, "checkboxinput"),
    (forms.Textarea, "textarea"),
    (forms.NumberInput, "numberinput"),
    (forms.TelInput, "telinput"),
    (forms.TextInput, "textinput"),
)


@register.filter
def widget_type(bound_field):
    """Return a stable name for a form widget, including custom subclasses."""
    widget = bound_field.field.widget
    for widget_class, name in WIDGETS:
        if isinstance(widget, widget_class):
            return name
    return type(widget).__name__.lower()


@register.filter
def is_conditional(bound_field):
    """True when a field only appears after another answer is chosen."""
    return bool(bound_field.field.widget.attrs.get("data-reveal-when"))
