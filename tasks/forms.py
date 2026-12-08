from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from django.utils.text import slugify
from .models import Task


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Email")

    class Meta:
        model = User
        fields = ("email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Аккаунт с таким email уже существует.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        email = self.cleaned_data["email"]
        # Django User требует username; создаём технический уникальный username из email.
        base = slugify(email.split("@")[0])[:120] or "user"
        username = base
        suffix = 1
        while User.objects.filter(username=username).exists():
            suffix += 1
            username = f"{base}-{suffix}"
        user.username = username
        user.email = email
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Email или логин")


class TaskForm(forms.ModelForm):
    # Пользователь вводит длительность числом в минутах или днях.
    duration_value = forms.IntegerField(min_value=1, label="Время")
    duration_unit = forms.ChoiceField(
        choices=(("minutes", "минут"), ("days", "дней")),
        label="Единица времени"
    )

    class Meta:
        model = Task
        fields = ("title", "description", "is_important", "is_done")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            mins = self.instance.duration_minutes
            if mins % 1440 == 0:
                self.fields["duration_value"].initial = mins // 1440
                self.fields["duration_unit"].initial = "days"
            else:
                self.fields["duration_value"].initial = mins
                self.fields["duration_unit"].initial = "minutes"

    def save(self, commit=True):
        task = super().save(commit=False)
        value = self.cleaned_data["duration_value"]
        unit = self.cleaned_data["duration_unit"]
        task.duration_minutes = value * (1440 if unit == "days" else 1)
        if commit:
            task.save()
            self.save_m2m()
        return task
