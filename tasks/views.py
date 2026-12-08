import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import RegisterForm, LoginForm, TaskForm
from .models import Task, TimePreset, TelegramProfile


def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "registration/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("home")
    return render(request, "registration/login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("login")


def _verify_telegram_login(data):
    # Проверка подписи Telegram Login Widget: нельзя доверять переданному telegram_id без HMAC.
    if not settings.TELEGRAM_BOT_TOKEN:
        return False
    received_hash = data.get("hash", "")
    if not received_hash:
        return False
    auth_date = int(data.get("auth_date", "0"))
    if abs(int(time.time()) - auth_date) > 300:
        return False
    check_data = {k: v for k, v in data.items() if k != "hash"}
    check_string = "\n".join(f"{k}={check_data[k]}" for k in sorted(check_data))
    secret_key = hashlib.sha256(settings.TELEGRAM_BOT_TOKEN.encode()).digest()
    calculated = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(calculated, received_hash)


def _get_or_create_telegram_user(data):
    telegram_id = int(data["id"])
    profile = TelegramProfile.objects.select_related("user").filter(telegram_id=telegram_id).first()
    if profile:
        profile.username = data.get("username", "")
        profile.first_name = data.get("first_name", "")
        profile.save(update_fields=["username", "first_name"])
        return profile.user

    # Новый Telegram-пользователь получает отдельный аккаунт без пароля.
    username = f"tg_{telegram_id}"
    user, _ = User.objects.get_or_create(username=username, defaults={"first_name": data.get("first_name", "")})
    user.set_unusable_password()
    user.save()
    TelegramProfile.objects.create(
        user=user, telegram_id=telegram_id,
        username=data.get("username", ""), first_name=data.get("first_name", "")
    )
    return user


@require_POST
def telegram_login_view(request):
    # Сюда отправляет данные Telegram Login Widget.
    data = request.POST.dict()
    if not _verify_telegram_login(data):
        return HttpResponseBadRequest("Не удалось проверить авторизацию Telegram.")
    user = _get_or_create_telegram_user(data)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("home")


@require_POST
@login_required
def telegram_link_view(request):
    # Привязка Telegram к уже авторизованному email-аккаунту.
    data = request.POST.dict()
    if not _verify_telegram_login(data):
        return HttpResponseBadRequest("Не удалось проверить авторизацию Telegram.")
    telegram_id = int(data["id"])
    if TelegramProfile.objects.filter(telegram_id=telegram_id).exclude(user=request.user).exists():
        messages.error(request, "Этот Telegram уже привязан к другому аккаунту.")
        return redirect("home")
    TelegramProfile.objects.update_or_create(
        user=request.user,
        defaults={
            "telegram_id": telegram_id,
            "username": data.get("username", ""),
            "first_name": data.get("first_name", ""),
        },
    )
    messages.success(request, "Telegram привязан к аккаунту.")
    return redirect("home")


@login_required
def home(request):
    # В обычных списках и случайных подборках показываем только невыполненные задачи.
    presets = TimePreset.objects.filter(is_active=True).order_by("sort_order", "duration_minutes")
    active_tasks = Task.objects.filter(user=request.user, is_done=False).select_related("preset")
    preset_sections = []
    for preset in presets:
        # На главной показываем до пяти случайных примеров; ссылка открывает полный список.
        preset_sections.append({
            "preset": preset,
            "tasks": list(active_tasks.filter(preset=preset).order_by("?")[:5]),
            "random_task": active_tasks.filter(preset=preset).order_by("?").first(),
        })
    overflow = list(active_tasks.filter(preset__isnull=True).order_by("?")[:5])
    return render(request, "tasks/home.html", {
        "preset_sections": preset_sections, "presets": presets, "overflow": overflow,
        "important_count": active_tasks.filter(is_important=True).count(),
    })


@login_required
def task_list(request, preset_id=None):
    tasks = Task.objects.filter(user=request.user, is_done=False).select_related("preset")
    preset = None
    if preset_id is not None:
        preset = get_object_or_404(TimePreset, pk=preset_id, is_active=True)
        tasks = tasks.filter(preset=preset)
    elif request.GET.get("important") == "1":
        tasks = tasks.filter(is_important=True)
    return render(request, "tasks/task_list.html", {"tasks": tasks, "preset": preset})


@login_required
def task_random(request, preset_id):
    preset = get_object_or_404(TimePreset, pk=preset_id, is_active=True)
    # Независимо от важности выбираем одну невыполненную задачу из выбранной категории.
    task = Task.objects.filter(user=request.user, is_done=False, preset=preset).order_by("?").first()
    if task is None:
        messages.info(request, "В этой категории пока нет невыполненных задач.")
        return redirect("home")
    return redirect("task_detail", pk=task.pk)


@login_required
def task_create(request):
    form = TaskForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.user = request.user
        task.save()
        messages.success(request, "Задача создана.")
        return redirect("task_detail", pk=task.pk)
    return render(request, "tasks/task_form.html", {"form": form, "heading": "Новая задача"})


@login_required
def task_edit(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    form = TaskForm(request.POST or None, instance=task)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Задача обновлена.")
        return redirect("task_detail", pk=task.pk)
    return render(request, "tasks/task_form.html", {"form": form, "heading": "Редактировать задачу"})


@login_required
def task_detail(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    return render(request, "tasks/task_detail.html", {"task": task})


@login_required
@require_POST
def task_delete(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    task.delete()
    messages.success(request, "Задача удалена.")
    return redirect("home")


@login_required
@require_POST
def task_toggle_done(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    task.is_done = not task.is_done
    task.save(update_fields=["is_done", "updated_at"])
    return redirect("home")


@login_required
def completed_tasks(request):
    tasks = Task.objects.filter(user=request.user, is_done=True).select_related("preset")
    return render(request, "tasks/completed.html", {"tasks": tasks})
