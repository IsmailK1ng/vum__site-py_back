"""
Кто открыл мини-апп.

Telegram подписывает данные пользователя токеном бота (initData). Фронт шлёт их
в заголовке каждого запроса; telegram_id берётся только отсюда, из тела — никогда.
Cookie не используются: в веб-версии Telegram страница живёт в чужом iframe.
"""
from datetime import timedelta

from aiogram.utils.web_app import safe_parse_webapp_init_data
from django.utils import timezone

from main.models import TelegramUser
from main.services.telegram.bot_service import BotService

HEADER = 'X-Telegram-Init-Data'
MAX_AGE = timedelta(hours=24)
LANGUAGES = ('ru', 'uz', 'en')


class AuthError(Exception):
    """Подпись не сошлась или данные устарели."""


def normalize_language(code) -> str | None:
    code = str(code or '')[:2].lower()
    return code if code in LANGUAGES else None


def get_telegram_user(request) -> tuple[TelegramUser | None, object | None]:
    """
    (пользователь из БД, данные из Telegram). Без заголовка — (None, None):
    каталог можно смотреть и в обычном браузере.
    """
    raw = request.headers.get(HEADER, '')
    if not raw:
        return None, None

    token = BotService.get_config().bot_token
    if not token:
        raise AuthError('bot token is not configured')

    try:
        data = safe_parse_webapp_init_data(token, raw)
    except ValueError as exc:
        raise AuthError('bad signature') from exc

    if timezone.now() - data.auth_date > MAX_AGE:
        raise AuthError('expired')
    if data.user is None:
        raise AuthError('no user')

    tg = data.user
    user, created = TelegramUser.objects.get_or_create(
        telegram_id=tg.id,
        defaults={
            'username': tg.username,
            'language': normalize_language(tg.language_code) or 'ru',
        },
    )
    if not created:
        fields = {'last_active': timezone.now()}
        if tg.username and tg.username != user.username:
            fields['username'] = tg.username
        TelegramUser.objects.filter(pk=user.pk).update(**fields)
    return user, tg
