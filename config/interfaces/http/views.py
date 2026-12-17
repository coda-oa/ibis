from config.readers.module_1 import module_1_report
from django.shortcuts import render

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


def placeholder(request, key):
    return render(
        request,
        "placeholder.html",
        {"nav_active": key, "page_title": PAGES[key]},
    )
