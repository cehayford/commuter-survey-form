from django.db import models


class SurveyResponse(models.Model):
    """One completed questionnaire. Answers are stored as a JSON object keyed by field name."""

    answers = models.JSONField()
    entry = models.CharField(max_length=40, blank=True)
    enumerator = models.CharField(max_length=40, blank=True)
    location = models.CharField(max_length=120, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-submitted_at"]
        verbose_name = "survey response"

    def __str__(self):
        return f"Response {self.pk}"
