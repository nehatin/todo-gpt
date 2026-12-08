import math
from django.conf import settings
from django.db import models
from django.utils import timezone


class TelegramProfile(models.Model):
    # Связь Telegram ID с единым аккаунтом Django.
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="telegram_profile")
    telegram_id = models.BigIntegerField(unique=True, db_index=True)
    username = models.CharField(max_length=150, blank=True)
    first_name = models.CharField(max_length=150, blank=True)
    linked_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Telegram {self.telegram_id} → {self.user}"


class TimePreset(models.Model):
    # Пресеты можно добавлять, менять и сортировать в Django Admin.
    name = models.CharField("Название", max_length=80, unique=True)
    duration_minutes = models.PositiveIntegerField("Длительность в минутах", unique=True)
    sort_order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ("sort_order", "duration_minutes")
        verbose_name = "Временной пресет"
        verbose_name_plural = "Временные пресеты"

    def __str__(self):
        return self.name


class Task(models.Model):
    # Все запросы к задачам обязательно фильтруются по владельцу.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField("Название", max_length=200)
    description = models.TextField("Описание", blank=True)
    duration_minutes = models.PositiveIntegerField("Время выполнения (минуты)")
    preset = models.ForeignKey(TimePreset, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="tasks", verbose_name="Временная категория")
    is_important = models.BooleanField("Важная", default=False)
    is_done = models.BooleanField("Выполнена", default=False)
    created_at = models.DateTimeField("Дата создания", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("Изменена", auto_now=True)

    class Meta:
        ordering = ("-is_important", "-created_at")
        verbose_name = "Задача"
        verbose_name_plural = "Задачи"
        indexes = [
            models.Index(fields=["user", "is_done", "preset"]),
            models.Index(fields=["user", "is_important", "is_done"]),
        ]

    def save(self, *args, **kwargs):
        # Категория — первый активный пресет, длительность которого >= длительности задачи.
        # Если задача длиннее самого большого пресета, preset остаётся пустым ("Больше недели").
        if self.duration_minutes:
            self.preset = TimePreset.objects.filter(
                is_active=True, duration_minutes__gte=self.duration_minutes
            ).order_by("duration_minutes", "sort_order").first()
        super().save(*args, **kwargs)

    @property
    def duration_label(self):
        # Удобное представление длительности для карточки задачи.
        minutes = self.duration_minutes
        if minutes < 60:
            return f"{minutes} мин."
        if minutes % 1440 == 0:
            days = minutes // 1440
            return f"{days} дн."
        if minutes % 60 == 0:
            return f"{minutes // 60} ч."
        return f"{minutes // 60} ч. {minutes % 60} мин."

    @property
    def bucket_label(self):
        return self.preset.name if self.preset_id else "Больше недели"

    def __str__(self):
        return self.title
