from .content import STUDY


def study(request):
    """Make the study identity available to every template."""
    return {"study": STUDY}
