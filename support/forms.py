from django import forms

from .models import Feedback, SupportTicket


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ("rating", "category", "message")
        widgets = {"rating": forms.RadioSelect, "message": forms.Textarea(attrs={"rows": 4})}


class TicketForm(forms.ModelForm):
    class Meta:
        model = SupportTicket
        fields = ("subject", "message")
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}
