from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render

from chatbot.models import ChatMessage
from plants.models import CareReport, DiseaseScan, Identification
from reminders.models import Reminder

from .forms import AvatarForm, LoginForm, ProfileForm, RegisterForm, UserForm
from .models import Profile


class GreenLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to GreenMind AI! Your account is ready.")
        return redirect("core:dashboard")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    user_form = UserForm(request.POST or None, instance=request.user, prefix="u")
    profile_form = ProfileForm(request.POST or None, instance=profile_obj, prefix="p")
    avatar_form = AvatarForm(request.POST or None, request.FILES or None, prefix="a")
    if (
        request.method == "POST"
        and user_form.is_valid()
        and profile_form.is_valid()
        and avatar_form.is_valid()
    ):
        user_form.save()
        profile_obj = profile_form.save()
        avatar_form.apply(profile_obj)
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")

    stats = {
        "identifications": Identification.objects.filter(user=request.user).count(),
        "scans": DiseaseScan.objects.filter(user=request.user).count(),
        "reports": CareReport.objects.filter(user=request.user).count(),
        "reminders": Reminder.objects.filter(user=request.user, is_completed=False).count(),
        "chats": ChatMessage.objects.filter(user=request.user, role="user").count(),
    }
    return render(
        request,
        "accounts/profile.html",
        {"user_form": user_form, "profile_form": profile_form, "avatar_form": avatar_form, "profile": profile_obj, "stats": stats},
    )


@login_required
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed.")
        return redirect("accounts:profile")
    return render(request, "accounts/password.html", {"form": form})


@login_required
def delete_account(request):
    if request.method == "POST":
        request.user.delete()
        messages.info(request, "Your account and all your data were deleted.")
        return redirect("core:home")
    return render(request, "accounts/delete.html")
