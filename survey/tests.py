import os
from datetime import timedelta
from io import BytesIO, StringIO
from unittest import mock

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from .export import responses_csv, responses_xlsx
from .forms import BookingForm, ServiceForm
from .models import SurveyResponse
from .presentation import numbered_fields

JOURNEY = {
    "start": "Madina",
    "destination": "Kwame Nkrumah Circle",
    "frequency": "daily",
    "morning": "6-9",
    "evening": "4-6",
    "fare": "5.00",
}
PROBLEM = {
    "problems": ["long-wait"],
    "problem_other": "",
}
SERVICE = {
    "useful": "very",
    "likely": "very",
    "features": ["fixed-time", "guaranteed-seat", "nearby-pickup"],
    "extra_pay": "no",
    "extra_amount": "",
}
BOOKING = {
    "booking": "app",
    "booking_other": "",
    "payment": "momo",
    "payment_other": "",
    "packages": "weekly",
    "concern": "other",
    "concern_other": "Safety on the last stretch",
    "wish": "",
}
PILOT_NO = {
    "pilot": "no",
    "pilot_name": "Ama Mensah",
    "pilot_phone": "024 000 0000",
    "pilot_consent": "on",
}


class SurveyFlowTests(TestCase):
    def start(self):
        self.client.get(reverse("survey:landing"), {"entry": "landing", "enum": "E7", "loc": "Madina"})
        self.client.post(reverse("survey:consent"), {"consent": "yes"})

    def complete_first_four(self):
        self.start()
        for index, data in enumerate([JOURNEY, PROBLEM, SERVICE, BOOKING]):
            response = self.client.post(reverse("survey:step", kwargs={"step": index}), data)
            self.assertEqual(response.status_code, 302)

    def test_landing_shows_greeting_and_timestamp(self):
        response = self.client.get(reverse("survey:landing"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<time")
        self.assertContains(response, "data-greeting")
        self.assertRegex(response.content.decode(), r"Good (morning|afternoon|evening)")

    def test_landing_uses_rush_ride_brand_without_stale_links(self):
        response = self.client.get(reverse("survey:landing"))
        self.assertNotContains(response, "rash-go")
        self.assertNotContains(response, "Rash Ride")
        self.assertContains(response, "Rush Ride")
        self.assertContains(response, "A two-minute survey about your daily commute.")

    def test_declining_records_nothing(self):
        self.client.get(reverse("survey:landing"))
        response = self.client.post(reverse("survey:consent"), {"consent": "no"})
        self.assertRedirects(response, reverse("survey:declined"))
        self.assertEqual(SurveyResponse.objects.count(), 0)
        self.assertNotIn("survey", self.client.session)

    def test_consent_requires_a_choice(self):
        self.client.get(reverse("survey:landing"))
        response = self.client.post(reverse("survey:consent"), {})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please choose Yes or No to continue.")
        self.assertIsNone(self.client.session["survey"]["started_at"])

    def test_full_flow_saves_one_response_with_metadata(self):
        self.start()
        for index, data in enumerate([JOURNEY, PROBLEM, SERVICE, BOOKING]):
            response = self.client.post(reverse("survey:step", kwargs={"step": index}), data)
            self.assertEqual(response.status_code, 302)

        response = self.client.post(
            reverse("survey:step", kwargs={"step": 4}), PILOT_NO, follow=True,
        )
        self.assertContains(response, "Thank you for your time.")
        self.assertContains(response, "RR-")

        self.assertEqual(SurveyResponse.objects.count(), 1)
        saved = SurveyResponse.objects.get()
        self.assertEqual(saved.answers["start"], "Madina")
        self.assertEqual(saved.answers["fare"], "5.00")
        self.assertEqual(saved.answers["problems"], ["long-wait"])
        self.assertEqual(saved.answers["features"], ["fixed-time", "guaranteed-seat", "nearby-pickup"])
        self.assertEqual(saved.answers["concern_other"], "Safety on the last stretch")
        self.assertEqual(saved.answers["pilot_name"], "")
        self.assertEqual(saved.answers["pilot_phone"], "")
        self.assertIs(saved.answers["pilot_consent"], False)
        self.assertEqual(saved.entry, "landing")
        self.assertNotIn("enumerator", saved.answers)
        self.assertNotIn("location", saved.answers)
        self.assertIsNotNone(saved.started_at)

    def test_step_without_consent_redirects_to_consent(self):
        response = self.client.get(reverse("survey:step", kwargs={"step": 0}))
        self.assertRedirects(response, reverse("survey:consent"))

    def test_cannot_skip_ahead(self):
        self.start()
        response = self.client.get(reverse("survey:step", kwargs={"step": 2}))
        self.assertRedirects(response, reverse("survey:step", kwargs={"step": 0}))

    def test_out_of_range_step_is_not_found(self):
        self.start()
        response = self.client.get(reverse("survey:step", kwargs={"step": 9}))
        self.assertEqual(response.status_code, 404)

    def test_invalid_step_is_not_saved_and_shows_errors(self):
        self.start()
        response = self.client.post(reverse("survey:step", kwargs={"step": 0}), {})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter your starting area.")
        self.assertEqual(self.client.session["survey"]["answers"], {})

    def test_feature_choice_limit_is_enforced(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        self.client.post(reverse("survey:step", kwargs={"step": 1}), PROBLEM)
        data = dict(
            SERVICE,
            features=["fixed-time", "guaranteed-seat", "nearby-pickup", "app-booking"],
        )
        response = self.client.post(reverse("survey:step", kwargs={"step": 2}), data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose no more than 3.")
        self.assertNotIn("features", self.client.session["survey"]["answers"])

    def test_other_problem_requires_text(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        response = self.client.post(
            reverse("survey:step", kwargs={"step": 1}),
            {"problems": ["other"], "problem_other": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please specify.")

    def test_problem_step_renders_multi_select_and_exclusive_hooks(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        response = self.client.get(reverse("survey:step", kwargs={"step": 1}))
        self.assertContains(response, "What is your biggest transport problem?")
        self.assertContains(response, "All of the above")
        self.assertContains(response, 'data-max-choices="3"')
        self.assertContains(response, 'data-exclusive-values="all,none"')

    def test_problem_accepts_up_to_three_choices(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        response = self.client.post(
            reverse("survey:step", kwargs={"step": 1}),
            {"problems": ["long-wait", "overcrowding", "late"], "problem_other": ""},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["survey"]["answers"]["problems"],
            ["long-wait", "overcrowding", "late"],
        )

    def test_problem_rejects_more_than_three_choices(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        response = self.client.post(
            reverse("survey:step", kwargs={"step": 1}),
            {
                "problems": ["long-wait", "overcrowding", "late", "changing-fares"],
                "problem_other": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose no more than 3.")
        self.assertNotIn("problems", self.client.session["survey"]["answers"])

    def test_problem_all_and_none_options_are_exclusive(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)

        for exclusive in ("all", "none"):
            response = self.client.post(
                reverse("survey:step", kwargs={"step": 1}),
                {"problems": [exclusive, "long-wait"], "problem_other": ""},
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(
                response,
                "Choose All of the above or No major problem on its own.",
            )
            self.assertNotIn("problems", self.client.session["survey"]["answers"])

        response = self.client.post(
            reverse("survey:step", kwargs={"step": 1}),
            {"problems": ["all"], "problem_other": ""},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["survey"]["answers"]["problems"], ["all"])

    def test_extra_amount_required_when_willing_to_pay_more(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        self.client.post(reverse("survey:step", kwargs={"step": 1}), PROBLEM)
        data = dict(SERVICE, extra_pay="yes", extra_amount="")
        response = self.client.post(reverse("survey:step", kwargs={"step": 2}), data)
        self.assertContains(response, "Enter the most you would pay.")

    def test_extra_amount_cleared_when_not_paying_more(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        self.client.post(reverse("survey:step", kwargs={"step": 1}), PROBLEM)
        data = dict(SERVICE, extra_pay="no", extra_amount="2.00")
        response = self.client.post(reverse("survey:step", kwargs={"step": 2}), data)
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(self.client.session["survey"]["answers"]["extra_amount"])

    def test_pilot_requires_name_phone_and_consent(self):
        self.complete_first_four()
        data = {"pilot": "yes", "pilot_name": "", "pilot_phone": "abc", "pilot_consent": ""}
        response = self.client.post(reverse("survey:step", kwargs={"step": 4}), data)
        self.assertContains(response, "Enter your name.")
        self.assertContains(response, "Enter a phone number, for example 024 000 0000.")
        self.assertContains(response, "Please tick this box to be contacted.")

    def test_pilot_contact_is_saved_when_accepted(self):
        self.complete_first_four()
        data = {
            "pilot": "yes",
            "pilot_name": "Ama Mensah",
            "pilot_phone": "024 000 0000",
            "pilot_consent": "on",
        }
        response = self.client.post(reverse("survey:step", kwargs={"step": 4}), data)
        self.assertRedirects(response, reverse("survey:done"))
        saved = SurveyResponse.objects.get()
        self.assertEqual(saved.answers["pilot_name"], "Ama Mensah")
        self.assertEqual(saved.answers["pilot_phone"], "024 000 0000")
        self.assertIs(saved.answers["pilot_consent"], True)

    def test_landing_offers_to_resume_an_active_response(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        response = self.client.get(reverse("survey:landing"))
        self.assertContains(response, "Continue the survey")
        self.assertTrue(response.context["resuming"])
        self.assertEqual(response.context["current_part"], 2)

        response = self.client.get(reverse("survey:landing"), {"entry": "landing"})
        self.assertContains(response, "Start the survey")
        self.assertFalse(response.context["resuming"])

    def test_feature_step_renders_selection_limit_hooks(self):
        self.start()
        self.client.post(reverse("survey:step", kwargs={"step": 0}), JOURNEY)
        self.client.post(reverse("survey:step", kwargs={"step": 1}), PROBLEM)
        response = self.client.get(reverse("survey:step", kwargs={"step": 2}))
        self.assertContains(response, 'data-max-choices="3"')
        self.assertContains(response, "data-choice-count")


class PresentationTests(TestCase):
    def test_follow_up_fields_are_not_numbered(self):
        numbers = {row.field.name: row.number for row in numbered_fields(BookingForm())}
        self.assertEqual(numbers["booking"], 1)
        self.assertIsNone(numbers["booking_other"])
        self.assertEqual(numbers["payment"], 2)
        self.assertIsNone(numbers["payment_other"])
        self.assertEqual(numbers["packages"], 3)
        self.assertEqual(numbers["concern"], 4)
        self.assertIsNone(numbers["concern_other"])
        self.assertEqual(numbers["wish"], 5)

    def test_extra_payment_is_a_conditional_follow_up(self):
        rows = {row.field.name: row for row in numbered_fields(ServiceForm())}
        self.assertEqual(rows["extra_pay"].number, 4)
        self.assertTrue(rows["extra_amount"].conditional)
        self.assertIsNone(rows["extra_amount"].number)


class ExportTests(TestCase):
    def test_csv_has_header_and_one_row_per_response(self):
        SurveyResponse.objects.create(
            answers={"start": "Madina", "fare": "5", "features": ["fixed-time", "guaranteed-seat"]},
            entry="landing",
        )
        SurveyResponse.objects.create(answers={"start": "Circle", "fare": "3"})
        response = responses_csv(SurveyResponse.objects.all())
        lines = response.content.decode().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("start", lines[0])
        self.assertIn("Madina", lines[1])
        self.assertIn("fixed-time; guaranteed-seat", lines[1])
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")

    def test_admin_export_action_requires_staff_login(self):
        response_row = SurveyResponse.objects.create(answers={"start": "Madina"})
        url = reverse("admin:survey_surveyresponse_changelist")
        payload = {"action": "export_csv", "_selected_action": [str(response_row.pk)]}
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)

        user = get_user_model().objects.create_superuser("admin", "a@example.com", "pw-for-tests-123")
        self.client.force_login(user)
        response = self.client.post(url, payload)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Madina", response.content.decode())

    def test_xlsx_has_header_and_one_row_per_response(self):
        SurveyResponse.objects.create(
            answers={"start": "Madina", "features": ["fixed-time", "guaranteed-seat"]},
            entry="landing",
        )
        response = responses_xlsx(SurveyResponse.objects.all())
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        sheet = load_workbook(BytesIO(response.content))["Responses"]
        headers = [cell.value for cell in sheet[1]]
        self.assertEqual(sheet.max_row, 2)
        self.assertIn("start", headers)
        self.assertEqual(sheet.cell(row=2, column=headers.index("start") + 1).value, "Madina")
        self.assertEqual(
            sheet.cell(row=2, column=headers.index("features") + 1).value,
            "fixed-time; guaranteed-seat",
        )


class DashboardTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            "staff", "staff@example.com", "pw-for-tests-123", is_staff=True,
        )
        self.visitor = get_user_model().objects.create_user(
            "visitor", "visitor@example.com", "pw-for-tests-123",
        )

    def test_dashboard_requires_staff_login(self):
        response = self.client.get(reverse("survey:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])

        self.client.force_login(self.visitor)
        response = self.client.get(reverse("survey:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_counts_collected_responses(self):
        SurveyResponse.objects.create(answers={"pilot": "yes"})
        SurveyResponse.objects.create(answers={"pilot": "yes"})
        old = SurveyResponse.objects.create(answers={"pilot": "no"})
        SurveyResponse.objects.filter(pk=old.pk).update(
            submitted_at=timezone.now() - timedelta(days=10),
        )

        self.client.force_login(self.staff)
        response = self.client.get(reverse("survey:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], 3)
        self.assertEqual(response.context["today_total"], 2)
        self.assertEqual(response.context["week_total"], 2)
        self.assertEqual(response.context["pilot_total"], 2)
        self.assertContains(response, "Survey responses")

    def test_dashboard_exports_require_staff_login(self):
        for file_format in ("csv", "xlsx"):
            response = self.client.get(
                reverse("survey:dashboard_export", args=[file_format]),
            )
            self.assertEqual(response.status_code, 302)

    def test_dashboard_downloads_csv_and_xlsx(self):
        SurveyResponse.objects.create(answers={"start": "Madina"})
        self.client.force_login(self.staff)

        csv_response = self.client.get(reverse("survey:dashboard_export", args=["csv"]))
        self.assertEqual(csv_response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("rush-ride-responses.csv", csv_response["Content-Disposition"])
        self.assertIn("Madina", csv_response.content.decode())

        xlsx_response = self.client.get(reverse("survey:dashboard_export", args=["xlsx"]))
        self.assertEqual(
            xlsx_response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertIn("rush-ride-responses.xlsx", xlsx_response["Content-Disposition"])
        sheet = load_workbook(BytesIO(xlsx_response.content))["Responses"]
        self.assertEqual(sheet.max_row, 2)

    def test_dashboard_export_rejects_unknown_format(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("survey:dashboard_export", args=["pdf"]))
        self.assertEqual(response.status_code, 404)


class AdminRoutingTests(TestCase):
    def test_default_admin_route_is_disabled(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 404)

    def test_admin_uses_configured_two_segment_path(self):
        url = reverse("admin:index")
        self.assertEqual(url, f"/{settings.ADMIN_PATH}/")
        self.assertEqual(
            len([segment for segment in url.split("/") if segment]),
            2,
        )

    def test_admin_branding_is_company_specific(self):
        self.assertEqual(admin.site.site_header, "Rush Ride survey administration")
        self.assertEqual(admin.site.site_title, "Rush Ride survey")
        self.assertEqual(admin.site.index_title, "Survey management")

    def test_admin_login_uses_custom_branding_and_styles(self):
        response = self.client.get(reverse("admin:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rush Ride survey administration")
        self.assertContains(response, "css/admin.css")
        self.assertNotContains(response, "Django administration")
        self.assertNotContains(response, "Django site admin")


class EnsureAdminCommandTests(TestCase):
    def test_creates_superuser_from_environment(self):
        with mock.patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "owner",
                "DJANGO_SUPERUSER_EMAIL": "owner@example.com",
                "DJANGO_SUPERUSER_PASSWORD": "a-strong-test-password",
            },
        ):
            call_command("ensure_admin", stdout=StringIO())

        user = get_user_model().objects.get(username="owner")
        self.assertEqual(user.email, "owner@example.com")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("a-strong-test-password"))

    def test_leaves_existing_account_unchanged(self):
        get_user_model().objects.create_superuser(
            "owner", "old@example.com", "old-password-123",
        )

        with mock.patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "owner",
                "DJANGO_SUPERUSER_EMAIL": "new@example.com",
                "DJANGO_SUPERUSER_PASSWORD": "new-password-456",
            },
        ):
            call_command("ensure_admin", stdout=StringIO())

        user = get_user_model().objects.get(username="owner")
        self.assertEqual(user.email, "old@example.com")
        self.assertTrue(user.check_password("old-password-123"))
        self.assertFalse(user.check_password("new-password-456"))

    def test_skips_without_credentials(self):
        with mock.patch.dict(
            os.environ,
            {"DJANGO_SUPERUSER_USERNAME": "", "DJANGO_SUPERUSER_PASSWORD": ""},
        ):
            call_command("ensure_admin", stdout=StringIO())

        self.assertFalse(get_user_model().objects.exists())
