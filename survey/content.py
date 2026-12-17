"""The study and its questionnaire in one place: metadata, order and copy."""

from dataclasses import dataclass

from django.forms import Form

from . import forms


@dataclass(frozen=True, slots=True)
class Study:
    organization: str
    location: str
    title: str
    subtitle: str
    duration: str
    contact_email: str
    purpose: str
    data_note: str


STUDY = Study(
    organization="Rush Ride",
    location="Accra, Ghana",
    title="2-minute commuter survey",
    subtitle=(
        "Market research for a scheduled passenger transport and advance seat "
        "reservation service in Accra."
    ),
    duration="About 2 minutes",
    contact_email="abdulrashidalhassan@proton.me",
    purpose=(
        "To understand how commuters travel now, what gets in the way, and what a "
        "scheduled service with fixed departure times and reserved seats should get right."
    ),
    data_note=(
        "Answers are stored without your name unless you choose to share contact "
        "details for the optional pilot."
    ),
)


@dataclass(frozen=True, slots=True)
class Step:
    key: str
    nav_label: str
    title: str
    intro: str
    summary: str
    form: type[Form]


STEPS: tuple[Step, ...] = (
    Step(
        key="journey",
        nav_label="Your journey",
        title="Your usual journey",
        intro="Tell us about the trip you make most often by trotro, shared taxi or bus.",
        summary="Your route, how often you travel, your usual times and today's fare.",
        form=forms.JourneyForm,
    ),
    Step(
        key="problems",
        nav_label="Your biggest problem",
        title="Your biggest transport problem",
        intro="Choose up to three problems, or choose All of the above.",
        summary="The problems that cost you the most time or money.",
        form=forms.ProblemForm,
    ),
    Step(
        key="service",
        nav_label="The service",
        title="A scheduled service with a reserved seat",
        intro=(
            "Imagine choosing a route and departure time, then booking and paying for a seat "
            "before you travel. You board at a known pickup point, leave at the scheduled time "
            "and have a guaranteed seat."
        ),
        summary=(
            "How useful and likely the service is, which features matter, and whether you "
            "would pay more."
        ),
        form=forms.ServiceForm,
    ),
    Step(
        key="booking",
        nav_label="Booking and payment",
        title="Booking, payment and concerns",
        intro="Tell us how you would prefer to book and pay, and what would make you hesitate.",
        summary="How you would book, pay, and what would concern you.",
        form=forms.BookingForm,
    ),
    Step(
        key="pilot",
        nav_label="Pilot contact",
        title="Optional: pilot contact",
        intro=(
            "If you would like to take part in the pilot, tell us how to reach you. Your first "
            "trip will be free, and providing these details is not a booking or payment commitment."
        ),
        summary="Optional name and phone number for a first free trip.",
        form=forms.PilotForm,
    ),
)

STEP_COUNT = len(STEPS)
