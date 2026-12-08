import asyncio
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from .models import TelegramProfile, Task, TimePreset

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
dp = Dispatcher()


@sync_to_async
def get_or_create_user(tg):
    # Регистрация прямо в Telegram — посещение сайта не требуется.
    profile = TelegramProfile.objects.select_related("user").filter(telegram_id=tg.id).first()
    if profile:
        return profile.user
    user, _ = User.objects.get_or_create(
        username=f"tg_{tg.id}",
        defaults={"first_name": tg.first_name or ""}
    )
    user.set_unusable_password()
    user.save()
    TelegramProfile.objects.create(
        user=user, telegram_id=tg.id, username=tg.username or "", first_name=tg.first_name or ""
    )
    return user


@sync_to_async
def get_presets():
    return list(TimePreset.objects.filter(is_active=True).order_by("sort_order", "duration_minutes"))


@sync_to_async
def get_tasks(user_id, preset_id=None, important=False):
    qs = Task.objects.filter(user_id=user_id, is_done=False).select_related("preset")
    if preset_id:
        qs = qs.filter(preset_id=preset_id)
    if important:
        qs = qs.filter(is_important=True)
    return list(qs.order_by("-is_important", "-created_at")[:30])


@sync_to_async
def create_task(user_id, title, description, duration, important):
    task = Task(user_id=user_id, title=title, description=description,
                duration_minutes=duration, is_important=important)
    task.save()
    return task.pk


@sync_to_async
def mark_done(user_id, task_id):
    task = Task.objects.filter(pk=task_id, user_id=user_id, is_done=False).first()
    if task:
        task.is_done = True
        task.save(update_fields=["is_done", "updated_at"])
        return True
    return False


@dp.message(CommandStart())
async def start(message: Message):
    user = await get_or_create_user(message.from_user)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать задачу", callback_data="new")],
        [InlineKeyboardButton(text="📋 Мои задачи", callback_data="list")],
        [InlineKeyboardButton(text="⭐ Важные", callback_data="important")],
        [InlineKeyboardButton(text="⏱ По времени", callback_data="presets")],
    ])
    await message.answer(
        f"Привет, {message.from_user.first_name or 'друг'}!\n"
        "Аккаунт создан или найден. Здесь можно управлять своими задачами.",
        reply_markup=kb
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "Команды:\n"
        "/start — главное меню\n"
        "/new — создать задачу\n"
        "/tasks — список задач\n"
        "/important — важные задачи\n"
        "/presets — категории времени\n\n"
        "Создание: /new Название | описание | минуты | важная(да/нет)"
    )


@dp.message(Command("new"))
async def new_task(message: Message):
    # Простой текстовый формат позволяет быстро создавать задачи без сложной FSM.
    raw = message.text.partition(" ")[2].strip()
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 3 or not parts[0]:
        await message.answer("Формат: /new Название | описание | минуты | важная(да/нет)")
        return
    try:
        duration = int(parts[2])
        if duration < 1 or duration > 525600:
            raise ValueError
    except ValueError:
        await message.answer("Время должно быть целым числом минут от 1 до 525600.")
        return
    important = len(parts) > 3 and parts[3].lower() in ("да", "yes", "1", "true")
    user = await get_or_create_user(message.from_user)
    task_id = await create_task(user.pk, parts[0], parts[1], duration, important)
    await message.answer(f"Задача #{task_id} создана. Время: {duration} мин.")


@dp.message(Command("tasks"))
async def tasks_command(message: Message):
    user = await get_or_create_user(message.from_user)
    tasks = await get_tasks(user.pk)
    if not tasks:
        await message.answer("Невыполненных задач нет.")
        return
    for task in tasks:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнить", callback_data=f"done:{task.pk}")]
        ])
        flag = "⭐ " if task.is_important else ""
        await message.answer(f"{flag}{task.title}\n{task.duration_label}\n{task.description or 'Без описания'}", reply_markup=kb)


@dp.message(Command("important"))
async def important_command(message: Message):
    user = await get_or_create_user(message.from_user)
    tasks = await get_tasks(user.pk, important=True)
    if not tasks:
        await message.answer("Важных невыполненных задач нет.")
        return
    for task in tasks:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнить", callback_data=f"done:{task.pk}")]
        ])
        await message.answer(f"⭐ {task.title}\n{task.duration_label}\n{task.description}", reply_markup=kb)


@dp.message(Command("presets"))
async def presets_command(message: Message):
    user = await get_or_create_user(message.from_user)
    presets = await get_presets()
    buttons = [[InlineKeyboardButton(text=p.name, callback_data=f"preset:{p.pk}")] for p in presets]
    await message.answer("Выбери временную категорию:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@dp.callback_query(F.data == "new")
async def new_help(callback: CallbackQuery):
    await callback.message.answer("Создание задачи: /new Название | описание | минуты | важная(да/нет)")
    await callback.answer()


@dp.callback_query(F.data == "list")
async def list_callback(callback: CallbackQuery):
    # Для callback используем автора нажатия, а не from_user сообщения бота.
    user = await get_or_create_user(callback.from_user)
    tasks = await get_tasks(user.pk)
    if not tasks:
        await callback.message.answer("Невыполненных задач нет.")
    for task in tasks:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнить", callback_data=f"done:{task.pk}")]
        ])
        flag = "⭐ " if task.is_important else ""
        await callback.message.answer(f"{flag}{task.title}\\n{task.duration_label}\\n{task.description or 'Без описания'}", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "important")
async def important_callback(callback: CallbackQuery):
    user = await get_or_create_user(callback.from_user)
    tasks = await get_tasks(user.pk, important=True)
    if not tasks:
        await callback.message.answer("Важных невыполненных задач нет.")
    for task in tasks:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнить", callback_data=f"done:{task.pk}")]
        ])
        await callback.message.answer(f"⭐ {task.title}\\n{task.duration_label}\\n{task.description or 'Без описания'}", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "presets")
async def presets_callback(callback: CallbackQuery):
    presets = await get_presets()
    buttons = [[InlineKeyboardButton(text=p.name, callback_data=f"preset:{p.pk}")] for p in presets]
    await callback.message.answer("Выбери временную категорию:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@dp.callback_query(F.data.startswith("preset:"))
async def preset_callback(callback: CallbackQuery):
    user = await get_or_create_user(callback.from_user)
    preset_id = int(callback.data.split(":")[1])
    tasks = await get_tasks(user.pk, preset_id=preset_id)
    if not tasks:
        await callback.message.answer("В этой категории нет невыполненных задач.")
    for task in tasks:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнить", callback_data=f"done:{task.pk}")]
        ])
        await callback.message.answer(f"{task.title}\n{task.duration_label}\n{task.description}", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("done:"))
async def done_callback(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    user = await get_or_create_user(callback.from_user)
    changed = await mark_done(user.pk, task_id)
    await callback.answer("Задача выполнена." if changed else "Задача не найдена.", show_alert=not changed)
    if changed:
        await callback.message.edit_reply_markup(reply_markup=None)


async def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан в .env")
    bot = Bot(TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
