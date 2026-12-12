from django.urls import path

from . import views

app_name = "survey"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("consent/", views.consent, name="consent"),
    path("survey/<int:step>/", views.step, name="step"),
    path("done/", views.done, name="done"),
    path("declined/", views.declined, name="declined"),
]
