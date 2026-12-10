from django import forms


class PhotoForm(forms.Form):
    photo = forms.ImageField(
        label="Plant photo",
        widget=forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
    )


class ReportForm(PhotoForm):
    plant_hint = forms.CharField(
        label="Plant name (optional)",
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g. Money plant"}),
    )
