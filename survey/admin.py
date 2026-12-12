from django.contrib import admin

from .export import responses_csv
from .models import SurveyResponse


@admin.register(SurveyResponse)
class SurveyResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "submitted_at", "location", "enumerator", "pilot_interest")
    list_filter = ("submitted_at", "enumerator")
    date_hierarchy = "submitted_at"
    search_fields = ("location", "enumerator")
    readonly_fields = ("submitted_at",)
    actions = ["export_csv"]

    @admin.display(description="Pilot interest", boolean=True)
    def pilot_interest(self, obj):
        return obj.answers.get("pilot") == "yes"

    @admin.action(description="Export selected responses to CSV")
    def export_csv(self, request, queryset):
        return responses_csv(queryset)
