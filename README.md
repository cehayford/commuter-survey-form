# Rush Ride commuter survey

A survey-first site and staff response admin for Rush Ride's planned scheduled passenger service
in Accra. The questionnaire follows the **2-Minute Commuter Survey Questionnaire** (Accra draft):
short market research about how people travel now and whether a scheduled service with advance
seat reservation would help.

The landing page introduces the study and the two-minute format; consent and data use are
explained on the next page. The survey itself is one question group per page with a progress bar,
server-side validation and back navigation:

1. Your usual journey
2. Your biggest transport problem (choose up to three, or All of the above)
3. The service (choose up to three features)
4. Booking, payment and concerns
5. Optional pilot contact

Consent is collected before part one. Declining ends the survey without saving anything. Answers
are held in the session until the final part is submitted, then stored as one `SurveyResponse`.
Conditional "Other" and follow-up fields are cleared server-side when they do not apply.

## Run locally

    pip install -r requirements.txt
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py runserver

Open http://127.0.0.1:8000/?entry=landing. The optional `entry` query parameter tags the response
source; no enumerator or location details are collected.

On Windows, run the dev server with `--noreload` if the autoreloader hits a `tcgetattr` error:

    python manage.py runserver --noreload

## Design

The site uses a crisp blue-and-white research-survey style: white surfaces, a light blue
background, deep navy text, a strong blue accent and a blue wordmark block. Mona Sans is
self-hosted from `static/fonts/` under the SIL Open Font License. There is no theme toggle, no
third-party font service, no analytics and no decorative icon set.

Survey pages are a single readable column with numbered questions, a progress bar and a persistent
primary action. The layout is responsive from small phones upward, keyboard focus is visible, and
motion is removed when the visitor prefers reduced motion.

## Content and architecture

- `survey/content.py` is the single source of study metadata, step order, labels, introductions
  and summaries.
- `survey/forms.py` holds validation, choice limits and conditional-field rules. The biggest
  problem allows up to three choices or the exclusive "All of the above" / "No major problem"
  options; the features question is capped at three.
- `survey/views.py` runs the session wizard, resume state, final save and the staff dashboard.
- `survey/presentation.py` numbers primary questions only; follow-up fields stay unnumbered.
- `survey/context_processors.py` exposes the study metadata to every template.
- `templates/survey/` contains the landing, consent, step, thank-you, declined and dashboard pages.
- `static/css/site.css` is the design system: blue-and-white palette, typography, form controls,
  responsive layout, reduced-motion support and keyboard-visible focus states.
- `static/js/` adds the local-time greeting and clock, choice counts, conditional fields and
  submit guard. Every page still works without JavaScript for the core flow.

The live greeting and clock use the visitor's device time; the server falls back to
`Africa/Accra`.

## Tests

    python manage.py check
    python manage.py test survey

The tests cover the full flow, consent and decline paths, selection limits, conditional fields,
pilot contact, CSV and Excel exports, dashboard counts and admin permissions.

## Production settings (environment variables)

- `DJANGO_SECRET_KEY`: required, long and random.
- `DJANGO_DEBUG=0`
- `DJANGO_ALLOWED_HOSTS=surveys.trotxi.com`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://surveys.trotxi.com`
- `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (and optional
  `POSTGRES_PORT`). Without `POSTGRES_HOST`, SQLite is used.
- `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`
  (optional): creates an admin account during deploy if that username does not exist.
  Remove the password variable after the first successful login; the account stays.
- `DJANGO_ADMIN_PATH`: exactly two URL segments, for example `rr-ops/7f3c9a`. Defaults to
  `rushride/control`. Set a private value in production; the old `/admin/` route is disabled.

On Render, `RENDER_EXTERNAL_HOSTNAME` is added to the allowed hosts and CSRF origins
automatically, and `DEBUG` is always off.

Sessions last one hour, which is enough time to finish the survey without leaving stale state in
the database.

## Dashboard and exporting

Staff can open `/dashboard/` for the response count, daily and weekly totals, pilot interest and
the latest responses. The page links to the admin and offers **Download Excel** and **Download
CSV** for the full dataset (`rush-ride-responses.xlsx` and `rush-ride-responses.csv`). Exports
include one column per answer key, with multi-select answers joined by semicolons.

Staff can also sign in at the configured admin path, open **Survey responses**, select rows and
choose **Export selected responses to CSV**. The admin uses "Rush Ride survey administration"
branding and is not available at `/admin/`; its default path is `/rushride/control/`, and
`DJANGO_ADMIN_PATH` overrides it with another two-segment path.

## Deploy

    docker build -t rush-ride-survey .
    docker run -p 8000:8000 --env-file .env rush-ride-survey

The container runs migrations before Gunicorn starts. On Render, set the production
environment variables in the dashboard; the repository `.env` file is not deployed.

SQLite is fine locally, but Render's filesystem is ephemeral. Use the PostgreSQL variables
for a production database so responses survive redeploys.
