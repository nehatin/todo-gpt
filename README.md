# Todo — Django 5 + PostgreSQL + Telegram

## Что уже включено
- Регистрация по email/паролю (username используется как логин).
- Вход по email-аккаунту через логин/пароль.
- Вход на сайт через Telegram Login Widget с проверкой HMAC.
- Создание Telegram-аккаунта при первом `/start`, без посещения сайта.
- Общая база задач для сайта и Telegram.
- Временные пресеты, автоматически выбирается ближайший больший.
- Важность — один checkbox; выполненные задачи исключены из обычных списков.
- Django Admin для пресетов, задач и Telegram-профилей.
- Базовые команды Telegram-бота на aiogram 3.

## Важно про текущую версию
Это стартовая рабочая основа. Следующим этапом нужно добавить полноценные Telegram-сценарии FSM для создания/редактирования карточек, настройки текстов/кнопок бота из админки, восстановление пароля по email, подтверждение email и безопасную привязку Telegram к существующему аккаунту через подтверждённый сценарий. Сейчас команда `/new` принимает данные в одной строке.

## Установка на Ubuntu
```bash
sudo apt update
sudo apt install python3-venv python3-pip postgresql postgresql-contrib nginx
sudo -u postgres createuser -P todo
sudo -u postgres createdb -O todo todo
```

```bash
cd /srv/todo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
python manage.py migrate
python manage.py createsuperuser
python manage.py shell -c "from tasks.models import TimePreset; [TimePreset.objects.get_or_create(name=n, duration_minutes=m, sort_order=i) for i,(n,m) in enumerate([('5 минут',5),('15 минут',15),('1 час',60),('3 часа',180),('1 день',1440),('2 дня',2880),('1 неделя',10080)])]"
python manage.py collectstatic --noinput
```

## Локальная проверка
```bash
python manage.py runserver 0.0.0.0:8000
```

## Запуск Telegram polling
```bash
source .venv/bin/activate
python -m tasks.telegram_bot
```

## Production
Примеры systemd и Nginx находятся в `deploy/`. Перед публикацией:
- задайте длинный случайный `SECRET_KEY`;
- задайте `DEBUG=False`, домен, HTTPS и Telegram bot token;
- настройте домен в BotFather для Telegram Login Widget;
- не запускайте `runserver` в production;
- используйте отдельного непривилегированного пользователя Linux для сервиса.
