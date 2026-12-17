import re

from config.data.models import PortalSettings
from django import forms

INPUT_CLASS = (
    "mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 "
    "text-sm text-zinc-900 shadow-sm focus:border-red-500 focus:outline-none "
    "focus:ring-2 focus:ring-red-500/20"
)


class PortalSettingsForm(forms.ModelForm):
    class Meta:
        model = PortalSettings
        fields = [
            "home_institution_name",
            "home_institution_name_type",
            "home_institution_id_value",
            "home_institution_id_type",
            "home_currency",
        ]
        widgets = {
            "home_institution_name": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "home_institution_name_type": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "home_institution_id_value": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "home_institution_id_type": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "home_currency": forms.TextInput(attrs={"class": INPUT_CLASS}),
        }
        help_texts = {
            "home_institution_name": (
                "Must match the OpenCost institution name in XML (case-insensitive)."
            ),
            "home_institution_name_type": "OpenCost name type, e.g. full or short.",
            "home_institution_id_value": (
                "Optional identifier for the home institution, e.g. a ROR URL."
            ),
            "home_institution_id_type": (
                "Identifier type, e.g. ror, isni or ringgold. Set together with the value."
            ),
            "home_currency": "3-letter ISO currency code, e.g. EUR.",
        }

    def clean_home_institution_name(self) -> str:
        return self.cleaned_data.get("home_institution_name", "").strip()

    def clean_home_institution_name_type(self) -> str:
        return self.cleaned_data.get("home_institution_name_type", "").strip()

    def clean_home_institution_id_value(self) -> str:
        return self.cleaned_data.get("home_institution_id_value", "").strip()

    def clean_home_institution_id_type(self) -> str:
        id_type = self.cleaned_data.get("home_institution_id_type", "").strip()
        id_value = self.cleaned_data.get("home_institution_id_value", "").strip()
        if bool(id_type) != bool(id_value):
            raise forms.ValidationError("Institution id value and id type must be set together.")
        return id_type

    def clean_home_currency(self) -> str:
        currency = self.cleaned_data.get("home_currency", "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise forms.ValidationError("Home currency must be a 3-letter ISO code, e.g. EUR.")
        return currency
