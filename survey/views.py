from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .content import STEP_COUNT, STEPS
from .export import responses_csv, responses_xlsx
from .forms import ConsentForm
from .models import SurveyResponse
from .presentation import numbered_fields

SESSION_KEY = "survey"
PILOT_KEY = "pilot_interest"
REFERENCE_KEY = "last_reference"


def _greeting_for(hour):
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _fresh_state(entry="", enumerator="", location=""):
    return {
        "entry": entry,
        "enumerator": enumerator,
        "location": location,
        "answers": {},
        "started_at": None,
        "furthest": 0,
    }


def _state(request):
    state = request.session.get(SESSION_KEY)
    if not state:
        return _fresh_state()
    state.setdefault("entry", "")
    state.setdefault("enumerator", "")
    state.setdefault("location", "")
    state.setdefault("answers", {})
    state.setdefault("started_at", None)
    state.setdefault("furthest", 0)
    return state


def _jsonable(data):
    values = {}
    for key, value in data.items():
        if isinstance(value, Decimal):
            values[key] = str(value)
        elif isinstance(value, list):
            values[key] = [str(item) for item in value]
        else:
            values[key] = value
    return values


@never_cache
@require_http_methods(["GET"])
def landing(request):
    params = request.GET
    reset = "entry" in params or "restart" in params
    if reset or SESSION_KEY not in request.session:
        state = _fresh_state(
            entry=params.get("entry", "")[:40],
            enumerator=params.get("enum", "")[:40],
            location=params.get("loc", "")[:120],
        )
        request.session[SESSION_KEY] = state
    else:
        state = _state(request)

    started = bool(state.get("started_at"))
    resume_step = min(state.get("furthest", 0), STEP_COUNT - 1) if started else None
    next_url = (
        reverse("survey:step", kwargs={"step": resume_step})
        if started
        else reverse("survey:consent")
    )
    now = timezone.localtime()
    return render(request, "survey/landing.html", {
        "greeting": _greeting_for(now.hour),
        "now": now,
        "steps": STEPS,
        "next_url": next_url,
        "resuming": started,
        "current_part": resume_step + 1 if started else 0,
    })


@never_cache
@require_http_methods(["GET", "POST"])
def consent(request):
    state = _state(request)
    if request.method == "GET" and state.get("started_at"):
        return redirect("survey:step", step=min(state.get("furthest", 0), STEP_COUNT - 1))

    form = ConsentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["consent"] == "no":
            request.session.pop(SESSION_KEY, None)
            return redirect("survey:declined")
        state = _fresh_state(
            entry=state.get("entry", ""),
            enumerator=state.get("enumerator", ""),
            location=state.get("location", ""),
        )
        state["started_at"] = timezone.now().isoformat()
        request.session[SESSION_KEY] = state
        return redirect("survey:step", step=0)

    return render(request, "survey/consent.html", {
        "form": form,
        "step_total": STEP_COUNT,
        "greeting": _greeting_for(timezone.localtime().hour),
    })


@never_cache
@require_http_methods(["GET", "POST"])
def step(request, step):
    if not 0 <= step < STEP_COUNT:
        raise Http404("No such part.")
    state = _state(request)
    if not state.get("started_at"):
        return redirect("survey:consent")

    furthest = min(state.get("furthest", 0), STEP_COUNT - 1)
    if step > furthest:
        return redirect("survey:step", step=furthest)

    config = STEPS[step]
    is_last = step == STEP_COUNT - 1

    if request.method == "POST":
        form = config.form(request.POST)
        if form.is_valid():
            state["answers"].update(_jsonable(form.cleaned_data))
            if is_last:
                return _finish(request, state)
            state["furthest"] = max(furthest, step + 1)
            request.session[SESSION_KEY] = state
            return redirect("survey:step", step=step + 1)
    else:
        form = config.form(initial=state["answers"])

    previous = (
        reverse("survey:step", kwargs={"step": step - 1})
        if step > 0
        else reverse("survey:consent")
    )
    return render(request, "survey/step.html", {
        "form": form,
        "fields": numbered_fields(form),
        "step_config": config,
        "step_number": step + 1,
        "step_total": STEP_COUNT,
        "progress": round((step + 1) / STEP_COUNT * 100),
        "previous": previous,
        "is_last": is_last,
    })


def _finish(request, state):
    response = SurveyResponse.objects.create(
        answers=state["answers"],
        entry=state.get("entry", ""),
        enumerator=state.get("enumerator", ""),
        location=state.get("location", ""),
        started_at=(
            datetime.fromisoformat(state["started_at"])
            if state.get("started_at")
            else None
        ),
    )
    request.session.pop(SESSION_KEY, None)
    request.session[PILOT_KEY] = state["answers"].get("pilot") == "yes"
    request.session[REFERENCE_KEY] = f"RR-{response.pk:06d}"
    return redirect("survey:done")


@never_cache
@require_http_methods(["GET"])
def done(request):
    return render(request, "survey/done.html", {
        "pilot_interest": request.session.pop(PILOT_KEY, False),
        "reference": request.session.pop(REFERENCE_KEY, ""),
        "now": timezone.localtime(),
    })


@never_cache
@require_http_methods(["GET"])
def declined(request):
    return render(request, "survey/declined.html")


@staff_member_required
@never_cache
@require_http_methods(["GET"])
def dashboard(request):
    today = timezone.localdate()
    week_ago = timezone.now() - timedelta(days=7)
    responses = SurveyResponse.objects.all()

    by_enumerator = (
        responses.values("enumerator")
        .annotate(total=Count("id"))
        .order_by("-total", "enumerator")
    )
    by_location = (
        responses.values("location")
        .annotate(total=Count("id"))
        .order_by("-total", "location")
    )

    return render(request, "survey/dashboard.html", {
        "total": responses.count(),
        "today_total": responses.filter(submitted_at__date=today).count(),
        "week_total": responses.filter(submitted_at__gte=week_ago).count(),
        "pilot_total": responses.filter(answers__pilot="yes").count(),
        "by_enumerator": by_enumerator,
        "by_location": by_location,
        "recent": responses.order_by("-submitted_at")[:8],
    })


@staff_member_required
@never_cache
@require_http_methods(["GET"])
def dashboard_export(request, file_format):
    responses = SurveyResponse.objects.all()
    if file_format == "csv":
        return responses_csv(responses)
    if file_format == "xlsx":
        return responses_xlsx(responses)
    raise Http404("Unknown export format.")
