from config.interfaces.http import views
from django.contrib import admin
from django.urls import path

urlpatterns = [
    path("", views.dashboard, name="overview"),
    path("module-1/", views.module_1, name="module-1"),
    path("module-1/sync/", views.module_1_sync, name="module-1-sync"),
    path("module-2/", views.placeholder, {"key": "module-2"}, name="module-2"),
    path("module-4/", views.placeholder, {"key": "module-4"}, name="module-4"),
    path("sources/", views.placeholder, {"key": "sources"}, name="sources"),
    path("import/", views.placeholder, {"key": "import"}, name="import"),
    path("reports/", views.placeholder, {"key": "reports"}, name="reports"),
    path("settings/", views.portal_settings, name="portal-settings"),
    path("admin/", admin.site.urls),
]
