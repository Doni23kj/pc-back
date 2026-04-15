import json

from django import forms
from unfold.widgets import UnfoldAdminTextareaWidget

from .models import Product


class ProductAdminForm(forms.ModelForm):
    specs = forms.JSONField(
        required=False,
        widget=UnfoldAdminTextareaWidget(
            attrs={
                "rows": 20,
                "style": "font-family: ui-monospace, SFMono-Regular, Menlo, monospace;",
            }
        ),
        help_text="Редактирование JSON со спецификациями товара.",
    )

    class Meta:
        model = Product
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["specs"] = json.dumps(
                self.instance.specs,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        else:
            self.initial["specs"] = "{}"

    def clean_specs(self):
        return self.cleaned_data.get("specs") or {}
