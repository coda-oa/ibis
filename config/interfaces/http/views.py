from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import SyncInProgress, sync_module1
from config.actions.portal_settings import get_portal_settings, save_portal_settings
from config.data import models
from config.readers.module_1 import module_1_report
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import PortalSettingsForm

PAGES = {
    "module-1": "Information provision",
    "module-2": "Publication production",
    "module-4": "Infrastructure & operations",
    "sources": "Data sources",
    "import": "Import & data quality",
    "reports": "Reports",
}


def dashboard(request):
    return render(
        request,
        "dashboard.html",
        {"nav_active": "overview", "page_title": "Overview"},
    )


def module_1(request):
    return render(
        request,
        "module_1.html",
        {
            "report": module_1_report(),
            "sources": tuple(models.Source.objects.order_by("name")),
            "nav_active": "module-1",
            "page_title": "Information provision",
        },
    )


@require_POST
def module_1_sync(request: HttpRequest) -> HttpResponse:
    source = get_object_or_404(models.Source, pk=request.POST.get("source_id"))
    try:
        settings = SyncSettings.from_env(source_name=source.name)
        summary = sync_module1(settings, builder=build_module1_xml)
    except SyncInProgress:
        messages.error(
            request,
            f"Sync already in progress for {source.name}.",
        )
        return redirect("module-1")
    except Exception as error:
        messages.error(
            request,
            f"Sync failed for {source.name}: {error}",
        )
        return redirect("module-1")

    counts = " ".join(f"{name}={summary.counts[name]}" for name in sorted(summary.counts))
    messages.success(request, f"Synchronized {source.name}: {counts}")
    for warning in summary.warnings:
        messages.warning(request, warning)
    return redirect("module-1")


def portal_settings(request: HttpRequest) -> HttpResponse:
    existing = get_portal_settings()
    if request.method == "POST":
        form = PortalSettingsForm(request.POST, instance=existing)
        if form.is_valid():
            save_portal_settings(
                home_institution_name=form.cleaned_data["home_institution_name"],
                home_institution_name_type=form.cleaned_data["home_institution_name_type"],
                home_institution_id_value=form.cleaned_data["home_institution_id_value"],
                home_institution_id_type=form.cleaned_data["home_institution_id_type"],
                home_currency=form.cleaned_data["home_currency"],
            )
            messages.success(request, "Portal settings saved.")
            return redirect("portal-settings")
    else:
        form = PortalSettingsForm(instance=existing)
    return render(
        request,
        "portal_settings.html",
        {
            "form": form,
            "nav_active": "settings",
            "page_title": "Portal settings",
        },
    )


def placeholder(request, key):
    return render(
        request,
        "placeholder.html",
        {"nav_active": key, "page_title": PAGES[key]},
    )
