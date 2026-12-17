from config.actions.portal_settings import get_portal_settings, save_portal_settings
from config.readers.module_1 import module_1_report
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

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
            "nav_active": "module-1",
            "page_title": "Information provision",
        },
    )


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
