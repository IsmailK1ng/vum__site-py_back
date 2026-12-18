"""
Вход в мини-апп из бота: кнопка меню у поля ввода, кнопка после /start
и команда /app. Включается полем BotConfig.miniapp_url.
"""
import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonDefault,
    MenuButtonWebApp,
    Message,
    WebAppInfo,
)
from asgiref.sync import sync_to_async

from main.models import TelegramUser
from main.services.telegram.bot_service import BotService
from main.services.telegram.utils import get_config

logger = logging.getLogger('bot')
router = Router(name='miniapp')

_MENU_BUTTON_TEXT = 'FAW'

_INVITE = {
    'ru': 'Каталог, лизинг и запись на тест-драйв — в приложении. Открывается прямо здесь.',
    'uz': "Katalog, lizing va test-drayvga yozilish — ilovada. Shu yerning o‘zida ochiladi.",
    'en': 'Catalogue, leasing and test drives — in the app. Opens right here.',
}

_OPEN_BTN = {
    'ru': 'Открыть приложение',
    'uz': 'Ilovani ochish',
    'en': 'Open the app',
}

_UNAVAILABLE = {
    'ru': 'Приложение пока не подключено. Воспользуйтесь кнопками меню.',
    'uz': "Ilova hali ulanmagan. Menyu tugmalaridan foydalaning.",
    'en': 'The app is not available yet. Please use the menu buttons.',
}

_PHONE_SAVED = {
    'ru': 'Номер сохранён.',
    'uz': 'Raqam saqlandi.',
    'en': 'Number saved.',
}


def get_miniapp_url(config) -> str:
    """Telegram принимает только https — на http sendMessage упал бы с ошибкой."""
    url = (config.miniapp_url or '').strip() if config else ''
    return url if url.startswith('https://') else ''


async def setup_menu_button(bot: Bot) -> None:
    """Кнопка слева от поля ввода. Ошибка здесь не должна мешать запуску бота."""
    url = get_miniapp_url(await get_config())
    button = (
        MenuButtonWebApp(text=_MENU_BUTTON_TEXT, web_app=WebAppInfo(url=url))
        if url else MenuButtonDefault()
    )
    try:
        await bot.set_chat_menu_button(menu_button=button)
        logger.info('Menu button: %s', url or 'default')
    except Exception as exc:
        logger.error('set_chat_menu_button failed: %s', exc)


async def send_miniapp_button(message: Message, lang: str) -> bool:
    """
    Именно inline-кнопка: из кнопки обычной клавиатуры Telegram
    открывает мини-апп без данных пользователя, и заявку не отправить.
    """
    url = get_miniapp_url(await get_config())
    if not url:
        return False
    await message.answer(
        _INVITE.get(lang, _INVITE['ru']),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=_OPEN_BTN.get(lang, _OPEN_BTN['ru']),
                web_app=WebAppInfo(url=url),
            ),
        ]]),
    )
    return True


@router.message(Command('app'))
async def handle_app_command(message: Message, user: TelegramUser | None):
    lang = user.language if user else 'ru'
    if not await send_miniapp_button(message, lang):
        await message.answer(_UNAVAILABLE.get(lang, _UNAVAILABLE['ru']))


@sync_to_async
def _save_phone(telegram_id: int, phone: str) -> None:
    BotService.update_user(telegram_id, phone=phone[:20])


@router.message(F.contact)
async def handle_shared_contact(message: Message, user: TelegramUser | None):
    """
    Кнопка «Поделиться номером» в мини-аппе присылает контакт в чат с ботом.
    Контакт при регистрации в чате обрабатывает start.py — он подключён раньше.
    """
    lang = user.language if user else 'ru'
    if message.contact.user_id != message.from_user.id:
        return
    await _save_phone(message.from_user.id, message.contact.phone_number)
    await message.answer(_PHONE_SAVED.get(lang, _PHONE_SAVED['ru']))
