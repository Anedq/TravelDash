from django import forms
from django.contrib.auth import password_validation

from .models import MAX_TRAVELERS, User


class ProfileForm(forms.Form):
    name = forms.CharField(min_length=2, max_length=100)
    email = forms.EmailField(max_length=254)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"])
        others = User.objects.filter(email__iexact=email)
        if self.user is not None:
            others = others.exclude(pk=self.user.pk)
        if others.exists():
            raise forms.ValidationError("Эта почта уже используется.")
        return email


class RegisterForm(ProfileForm):
    password = forms.CharField(min_length=8, max_length=128, strip=False)
    confirm_password = forms.CharField(min_length=8, max_length=128, strip=False)
    consent = forms.BooleanField(error_messages={"required": "Для регистрации нужно согласие."})

    def clean(self):
        data = super().clean()
        first, second = data.get("password"), data.get("confirm_password")
        if first is not None and second is not None and first != second:
            self.add_error("confirm_password", "Пароли не совпадают.")
        if first:
            candidate = User(name=data.get("name", ""), email=data.get("email", ""))
            try:
                password_validation.validate_password(first, candidate)
            except forms.ValidationError as exc:
                self.add_error("password", exc)
        return data


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=254)
    password = forms.CharField(max_length=128, strip=False)


class FeedbackForm(forms.Form):
    subject = forms.CharField(min_length=2, max_length=150)
    message = forms.CharField(min_length=10, max_length=4000)
    rating = forms.IntegerField(required=False, min_value=1, max_value=5)


class SearchForm(forms.Form):
    query = forms.CharField(min_length=1, max_length=100)


class CartForm(forms.Form):
    product_id = forms.IntegerField(min_value=1, max_value=2**63 - 1)
    quantity = forms.IntegerField(min_value=0, max_value=MAX_TRAVELERS)
