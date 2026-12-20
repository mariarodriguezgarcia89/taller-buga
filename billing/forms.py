from django import forms
from django.db.models import Q

from core.forms import BootstrapFormMixin

from .models import CatalogItem, Quote, QuoteLine


class QuoteForm(BootstrapFormMixin, forms.ModelForm):
    """Quote header. Insurer and discount are not editable: they come from the customer."""

    class Meta:
        model = Quote
        fields = ["customer", "vehicle", "issue_date", "valid_until", "notes"]
        widgets = {
            "issue_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "valid_until": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = self.fields["customer"].queryset.select_related("insurer")
        self.fields["customer"].empty_label = "Elige un cliente"
        self.fields["vehicle"].queryset = self.fields["vehicle"].queryset.select_related("customer")
        self.fields["vehicle"].empty_label = "Elige un vehículo"

    def clean(self):
        cleaned_data = super().clean()
        issue_date = cleaned_data.get("issue_date")
        valid_until = cleaned_data.get("valid_until")
        if issue_date and valid_until and valid_until < issue_date:
            self.add_error("valid_until", "No puede ser anterior a la fecha del presupuesto.")
        return cleaned_data

    def save(self, commit=True):
        self.instance.apply_customer_insurer()
        return super().save(commit)


class QuoteLineForm(BootstrapFormMixin, forms.ModelForm):
    """One quote line. Picking a catalog item fills in description and price if left empty."""

    class Meta:
        model = QuoteLine
        fields = ["catalog_item", "description", "quantity", "unit_price"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        catalog_item = self.fields["catalog_item"]
        # Inactive items stay selectable only on lines that already use them.
        catalog_item.queryset = CatalogItem.objects.filter(
            Q(is_active=True) | Q(pk=self.instance.catalog_item_id)
        )
        catalog_item.empty_label = "Línea libre"
        self.fields["description"].required = False
        self.fields["unit_price"].required = False

    def clean(self):
        cleaned_data = super().clean()
        item = cleaned_data.get("catalog_item")
        if item:
            if not cleaned_data.get("description"):
                cleaned_data["description"] = item.description
            if cleaned_data.get("unit_price") is None:
                cleaned_data["unit_price"] = item.unit_price
        if not cleaned_data.get("description"):
            self.add_error("description", "Indica una descripción o elige un elemento del catálogo.")
        if cleaned_data.get("unit_price") is None and "unit_price" not in self.errors:
            self.add_error("unit_price", "Indica un precio o elige un elemento del catálogo.")
        return cleaned_data


QuoteLineFormSet = forms.inlineformset_factory(
    Quote,
    QuoteLine,
    form=QuoteLineForm,
    extra=0,
    min_num=1,
    validate_min=True,
    can_delete=True,
)
