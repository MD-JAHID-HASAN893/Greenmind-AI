from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from core.images import InvalidImage, make_avatar_data_url, read_upload

from .models import Profile

User = get_user_model()


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label="Full name", max_length=150)
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Username or email")

    def clean(self):
        username = self.cleaned_data.get("username", "")
        if "@" in username:
            user = User.objects.filter(email__iexact=username).first()
            if user:
                self.cleaned_data["username"] = user.get_username()
        return super().clean()


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "email")
        labels = {"first_name": "Full name"}


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ("phone", "location", "experience", "bio")
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}


class AvatarForm(forms.Form):
    photo = forms.ImageField(
        label="Profile picture",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/*"}),
        help_text="JPG, PNG or WEBP. It will be cropped to a square.",
    )
    remove = forms.BooleanField(label="Remove current picture", required=False)

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if not photo:
            return None
        photo.seek(0)
        try:
            data, _ = read_upload(photo)
        except InvalidImage as exc:
            raise forms.ValidationError(str(exc).replace("plant photo", "photo"))
        return make_avatar_data_url(data)

    def apply(self, profile):
        """Update profile.avatar. Returns True if something changed."""
        if self.cleaned_data.get("photo"):
            profile.avatar = self.cleaned_data["photo"]
        elif self.cleaned_data.get("remove"):
            profile.avatar = ""
        else:
            return False
        profile.save(update_fields=["avatar"])
        return True
