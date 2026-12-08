from django.conf import settings

def telegram_settings(request):
    # Имя бота нужно шаблону страницы входа для Telegram Login Widget.
    return {"TELEGRAM_BOT_USERNAME": settings.TELEGRAM_BOT_USERNAME}
