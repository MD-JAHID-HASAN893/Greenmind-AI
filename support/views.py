from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import FeedbackForm, TicketForm
from .models import Announcement, SupportTicket


@login_required
def feedback(request):
    form = FeedbackForm(request.POST or None, initial={"rating": 5})
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.user = request.user
        item.save()
        messages.success(request, "Thank you for your feedback!")
        return redirect("support:feedback")
    return render(request, "support/feedback.html", {"form": form})


@login_required
def tickets(request):
    form = TicketForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ticket = form.save(commit=False)
        ticket.user = request.user
        ticket.save()
        messages.success(request, "Your request was sent. We'll reply here.")
        return redirect("support:tickets")
    return render(
        request,
        "support/tickets.html",
        {"form": form, "tickets": SupportTicket.objects.filter(user=request.user)},
    )


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(SupportTicket, pk=pk, user=request.user)
    return render(request, "support/ticket_detail.html", {"ticket": ticket})


def announcements(request):
    return render(
        request,
        "support/announcements.html",
        {"announcements": Announcement.objects.filter(is_active=True)},
    )
