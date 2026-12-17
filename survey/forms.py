from django import forms
from django.core.validators import RegexValidator

OTHER = "other"
PHONE = RegexValidator(r"^\+?[0-9][0-9 ]{7,14}$", "Enter a phone number, for example 024 000 0000.")

YES_NO = [("yes", "Yes"), ("no", "No")]
CONSENT = [("yes", "Yes, start the survey"), ("no", "No, not now")]
PILOT = [("yes", "Yes, contact me"), ("no", "No, thank you")]
FREQUENCY = [("daily", "Every day"), ("4-5", "4-5 days a week"), ("2-3", "2-3 days a week"),
             ("weekly", "Once a week or less"), ("rare", "Rarely")]
MORNING = [("before6", "Before 6 a.m."), ("6-9", "6-9 a.m."), ("after9", "After 9 a.m."),
           ("varies", "My time varies")]
EVENING = [("before4", "Before 4 p.m."), ("4-6", "4-6 p.m."), ("after6", "After 6 p.m."),
           ("varies", "My time varies")]
PROBLEM = [
    ("long-wait", "Long waits"),
    ("hard-vehicle", "Hard to get a vehicle"),
    ("no-seat", "No seat / have to stand"),
    ("overcrowding", "Overcrowding"),
    ("uncertain-time", "Uncertain departure or arrival time"),
    ("changing-fares", "Changing fares"),
    ("late", "Late for work, school or appointments"),
    ("all", "All of the above"),
    ("none", "No major problem"),
    (OTHER, "Other"),
]
FEATURES = [
    ("fixed-time", "A departure time I can plan around"),
    ("guaranteed-seat", "A guaranteed seat"),
    ("nearby-pickup", "A pickup point close to home or work"),
    ("app-booking", "Booking from my phone"),
    ("cashless", "Paying without cash"),
    ("updates", "Updates when the vehicle is delayed"),
]
USEFUL = [("very", "Very useful"), ("useful", "Useful"), ("unsure", "Not sure"), ("not", "Not useful")]
LIKELY = [("very", "Very likely"), ("likely", "Likely"), ("unsure", "Not sure"),
          ("unlikely", "Unlikely"), ("very-unlikely", "Very unlikely")]
EXTRA_PAY = [("yes", "Yes"), ("unsure", "Not sure"), ("no", "No")]
BOOKING = [("app", "Mobile app"), ("whatsapp", "WhatsApp"), ("ussd", "USSD or phone code"),
           ("call", "Phone call"), ("agent", "Booking agent"), (OTHER, "Other")]
PAYMENT = [("momo", "Mobile Money"), ("cash-agent", "Cash through an authorised agent"),
           ("card", "Bank card"), (OTHER, "Other")]
PACKAGES = [("per-journey", "Per journey"), ("weekly", "Weekly package"), ("monthly", "Monthly package"),
            ("flexible", "Flexible bundle of journeys"), ("none", "No interest")]
CONCERN = [("extra-cost", "Extra cost"), ("late-vehicle", "Vehicles not leaving on time"),
           ("pickup", "Pickup point is inconvenient"),
           ("lost-money", "Losing money if the vehicle does not operate"),
           ("refund", "Difficulty cancelling or getting a refund"), ("none", "No concern"), (OTHER, "Other")]


class CappedCheckboxSelectMultiple(forms.CheckboxSelectMultiple):
    """A checkbox group that carries its selection limit into the template and JS."""

    def __init__(self, attrs=None, max_choices=None, exclusive_values=None):
        self.max_choices = max_choices
        self.exclusive_values = exclusive_values or ()
        super().__init__(attrs=attrs)


def radio_select():
    return forms.RadioSelect(attrs={"class": "option-input"})


def checkbox_select(max_choices, exclusive_values=None):
    return CappedCheckboxSelectMultiple(
        attrs={"class": "option-input"},
        max_choices=max_choices,
        exclusive_values=exclusive_values,
    )


def text_input(placeholder="", reveal_when=None, **attrs):
    attributes = {"class": "input", "placeholder": placeholder, **attrs}
    if reveal_when:
        attributes["data-reveal-when"] = reveal_when
    return forms.TextInput(attrs=attributes)


def money_input(reveal_when=None):
    attributes = {
        "class": "input",
        "inputmode": "decimal",
        "min": "0",
        "step": "0.50",
        "placeholder": "0.00",
    }
    if reveal_when:
        attributes["data-reveal-when"] = reveal_when
    return forms.NumberInput(attrs=attributes)


class ChoiceLimitMixin:
    """Enforces upper limits on multi-select fields."""

    choice_limits = ()

    def clean(self):
        cleaned = super().clean()
        for field_name, limit in self.choice_limits:
            if len(cleaned.get(field_name) or []) > limit:
                self.add_error(field_name, f"Choose no more than {limit}.")
        return cleaned


class OtherSpecifyMixin:
    """Requires the free-text box when Other is selected, and clears it when not."""

    other_pairs = ()

    def clean(self):
        cleaned = super().clean()
        for choice_field, other_field in self.other_pairs:
            value = cleaned.get(choice_field)
            needs_detail = OTHER in value if isinstance(value, (list, tuple)) else value == OTHER
            if needs_detail:
                if not (cleaned.get(other_field) or "").strip():
                    self.add_error(other_field, "Please specify.")
            elif other_field in cleaned:
                cleaned[other_field] = ""
        return cleaned


class ConsentForm(forms.Form):
    consent = forms.ChoiceField(
        choices=CONSENT,
        widget=radio_select(),
        error_messages={"required": "Please choose Yes or No to continue."},
    )


class JourneyForm(forms.Form):
    start = forms.CharField(
        max_length=120,
        label="Starting area",
        error_messages={"required": "Enter your starting area."},
        widget=text_input("e.g. Madina", autocapitalize="words"),
    )
    destination = forms.CharField(
        max_length=120,
        label="Destination",
        error_messages={"required": "Enter your destination."},
        widget=text_input("e.g. Kwame Nkrumah Circle", autocapitalize="words"),
    )
    frequency = forms.ChoiceField(
        choices=FREQUENCY,
        widget=radio_select(),
        label="How often do you make this trip?",
        error_messages={"required": "Choose how often you travel."},
    )
    morning = forms.ChoiceField(
        choices=MORNING,
        widget=radio_select(),
        label="When do you usually travel in the morning?",
        error_messages={"required": "Choose a morning travel time."},
    )
    evening = forms.ChoiceField(
        choices=EVENING,
        widget=radio_select(),
        label="When do you usually travel in the evening?",
        error_messages={"required": "Choose an evening travel time."},
    )
    fare = forms.DecimalField(
        min_value=0,
        max_digits=8,
        decimal_places=2,
        label="One-way fare today (GHS)",
        error_messages={
            "required": "Enter today's fare.",
            "invalid": "Enter a number, for example 5.50.",
        },
        widget=money_input(),
    )


class ProblemForm(ChoiceLimitMixin, OtherSpecifyMixin, forms.Form):
    choice_limits = (("problems", 3),)
    other_pairs = (("problems", "problem_other"),)

    problems = forms.MultipleChoiceField(
        choices=PROBLEM,
        widget=checkbox_select(3, exclusive_values=("all", "none")),
        label="What is your biggest transport problem?",
        help_text="Choose up to three, or choose All of the above.",
        error_messages={"required": "Choose at least one option."},
    )
    problem_other = forms.CharField(
        max_length=160,
        required=False,
        label="Please specify",
        widget=text_input(
            "Tell us in a few words",
            reveal_when="problems:other",
        ),
    )

    def clean(self):
        cleaned = super().clean()
        selected = set(cleaned.get("problems") or [])
        if selected & {"all", "none"} and len(selected) > 1:
            self.add_error(
                "problems",
                "Choose All of the above or No major problem on its own.",
            )
        return cleaned


class ServiceForm(ChoiceLimitMixin, forms.Form):
    choice_limits = (("features", 3),)

    useful = forms.ChoiceField(
        choices=USEFUL,
        widget=radio_select(),
        label="How useful would this service be to you?",
        error_messages={"required": "Choose how useful it would be."},
    )
    likely = forms.ChoiceField(
        choices=LIKELY,
        widget=radio_select(),
        label="If it ran on your route, how likely would you be to try it?",
        error_messages={"required": "Choose how likely you are to try it."},
    )
    features = forms.MultipleChoiceField(
        choices=FEATURES,
        widget=checkbox_select(3),
        label="Which features would matter most?",
        help_text="Choose up to three.",
        error_messages={"required": "Choose at least one feature."},
    )
    extra_pay = forms.ChoiceField(
        choices=EXTRA_PAY,
        widget=radio_select(),
        label="Would you pay a small percentage more than your current fare for this service?",
        error_messages={"required": "Choose Yes, Not sure or No."},
    )
    extra_amount = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=8,
        decimal_places=2,
        label="The most extra you would pay for one trip (GHS)",
        error_messages={"invalid": "Enter a number, for example 1.50."},
        widget=money_input(reveal_when="extra_pay:yes,unsure"),
    )

    def clean(self):
        cleaned = super().clean()
        extra_pay = cleaned.get("extra_pay")
        if extra_pay in ("yes", "unsure"):
            if cleaned.get("extra_amount") is None:
                self.add_error("extra_amount", "Enter the most you would pay.")
        else:
            cleaned["extra_amount"] = None
        return cleaned


class BookingForm(OtherSpecifyMixin, forms.Form):
    other_pairs = (("booking", "booking_other"), ("payment", "payment_other"), ("concern", "concern_other"))

    booking = forms.ChoiceField(
        choices=BOOKING,
        widget=radio_select(),
        label="How would you prefer to book?",
        error_messages={"required": "Choose how you would like to book."},
    )
    booking_other = forms.CharField(
        max_length=160,
        required=False,
        label="Please specify",
        widget=text_input("How would you book?", reveal_when="booking:other"),
    )
    payment = forms.ChoiceField(
        choices=PAYMENT,
        widget=radio_select(),
        label="How would you prefer to pay?",
        error_messages={"required": "Choose how you would like to pay."},
    )
    payment_other = forms.CharField(
        max_length=160,
        required=False,
        label="Please specify",
        widget=text_input("How would you pay?", reveal_when="payment:other"),
    )
    packages = forms.ChoiceField(
        choices=PACKAGES,
        widget=radio_select(),
        label="How would you prefer to pay for your trips?",
        error_messages={"required": "Choose how you would pay for trips."},
    )
    concern = forms.ChoiceField(
        choices=CONCERN,
        widget=radio_select(),
        label="What is your biggest concern about using this service?",
        error_messages={"required": "Choose your biggest concern."},
    )
    concern_other = forms.CharField(
        max_length=160,
        required=False,
        label="Please specify",
        widget=text_input("What worries you?", reveal_when="concern:other"),
    )
    wish = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            "class": "input input--textarea",
            "rows": 3,
            "placeholder": "One sentence is enough",
        }),
        label="What is one thing that would make you use this service?",
    )


class PilotForm(forms.Form):
    pilot = forms.ChoiceField(
        choices=PILOT,
        widget=radio_select(),
        label="Would you like us to contact you about a possible pilot? Your first trip is free.",
        error_messages={"required": "Choose Yes or No."},
    )
    pilot_name = forms.CharField(
        max_length=120,
        required=False,
        label="Your name",
        widget=text_input("Name", autocomplete="name", reveal_when="pilot:yes"),
    )
    pilot_phone = forms.CharField(
        max_length=20,
        required=False,
        validators=[PHONE],
        label="Phone number",
        widget=forms.TelInput(attrs={
            "class": "input",
            "inputmode": "tel",
            "autocomplete": "tel",
            "placeholder": "024 000 0000",
            "data-reveal-when": "pilot:yes",
        }),
    )
    pilot_consent = forms.BooleanField(
        required=False,
        label="I agree to be contacted about a possible pilot.",
        widget=forms.CheckboxInput(attrs={
            "class": "check-input",
            "data-reveal-when": "pilot:yes",
        }),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("pilot") != "yes":
            cleaned["pilot_name"] = ""
            cleaned["pilot_phone"] = ""
            cleaned["pilot_consent"] = False
            return cleaned
        if not cleaned.get("pilot_name"):
            self.add_error("pilot_name", "Enter your name.")
        if not cleaned.get("pilot_phone"):
            self.add_error("pilot_phone", "Enter a phone number.")
        if not cleaned.get("pilot_consent"):
            self.add_error("pilot_consent", "Please tick this box to be contacted.")
        return cleaned
