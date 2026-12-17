from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Rush Ride survey administration"
admin.site.site_title = "Rush Ride survey"
admin.site.index_title = "Survey management"

urlpatterns = [
    path(f"{settings.ADMIN_PATH}/", admin.site.urls),
    path("", include("survey.urls")),
]
