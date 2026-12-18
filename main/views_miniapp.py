"""
Telegram Mini App: страница и JSON API.

Чтение доступно всем, запись — только с подписью Telegram (services/miniapp/auth.py).
Бизнес-логика общая с ботом: заявки создаёт BotService.
"""
import json
import logging
import re
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from django.contrib.staticfiles import finders
from django.core import signing
from django.core.cache import cache
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.template.loader import render_to_string
from django.utils import timezone, translation
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.csrf import csrf_exempt

from main.models import (
    ContactForm,
    Dealer,
    PartnerApplication,
    Product,
    ProductWishlist,
    REGION_LABELS,
)
from main.services.miniapp import content, images
from main.services.miniapp.auth import AuthError, get_telegram_user, normalize_language
from main.services.telegram import leasing_calc
from main.services.telegram.bot_service import TEST_DRIVE_TIME_SLOTS, BotService, _field

logger = logging.getLogger('django')

_WRITE_LIMIT = 10           # заявок на человека…
_WRITE_WINDOW = 10 * 60     # …за 10 минут
_DUPLICATE_WINDOW = timedelta(minutes=2)
_MAX_FILE = 10 * 1024 * 1024
_FILE_MAGIC = {
    '.pdf':  b'%PDF',
    '.doc':  b'\xd0\xcf\x11\xe0',
    '.xls':  b'\xd0\xcf\x11\xe0',
    '.docx': b'PK',
    '.xlsx': b'PK',
}
_INTERESTS = {
    'buy':     'Купить автомобиль',
    'price':   'Узнать цену',
    'service': 'Записаться на ТО',
    'other':   'Другое',
}


class ApiError(Exception):
    def __init__(self, code: str, status: int = 400, field: str = ''):
        super().__init__(code)
        self.code, self.status, self.field = code, status, field


def _error(code: str, status: int, field: str = '') -> JsonResponse:
    return JsonResponse({'ok': False, 'error': code, 'field': field}, status=status)


def api(method: str, auth: bool = False):
    """Подпись Telegram, язык, выключатель бота и единый формат ошибок."""
    def decorator(view):
        @csrf_exempt      # cookie не участвуют в авторизации — подделывать нечего
        @never_cache
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method != method:
                return _error('method', 405)
            try:
                if not BotService.get_config().is_active:
                    raise ApiError('maintenance', 503)
                try:
                    request.tg_user, request.tg_data = get_telegram_user(request)
                except AuthError as exc:
                    raise ApiError('auth_expired' if str(exc) == 'expired' else 'auth', 401)
                if auth and request.tg_user is None:
                    raise ApiError('auth', 401)

                request.lang = (
                    normalize_language(request.GET.get('lang'))
                    or (request.tg_user.language if request.tg_user else None)
                    or 'ru'
                )
                with translation.override(request.lang):
                    return JsonResponse({'ok': True, **(view(request, *args, **kwargs) or {})})
            except ApiError as exc:
                return _error(exc.code, exc.status, exc.field)
            except Exception:
                logger.exception('miniapp %s failed', view.__name__)
                return _error('server', 500)
        return wrapper
    return decorator


# ─── Страница ────────────────────────────────────────────────────────────────


def _asset_version() -> str:
    """Telegram крепко кеширует статику — версия в URL меняется вместе с файлом."""
    paths = [finders.find(f'miniapp/{name}') for name in ('app.css', 'app.js', 'i18n.js')]
    return str(max((int(Path(p).stat().st_mtime) for p in paths if p), default=0))


@never_cache
@xframe_options_exempt    # web.telegram.org открывает мини-апп в iframe
def miniapp_page(request):
    return HttpResponse(render_to_string('main/miniapp.html', {'version': _asset_version()}))


def image(request):
    try:
        url = images.build(request.GET.get('t', ''))
    except signing.BadSignature:
        return HttpResponseBadRequest()
    response = HttpResponseRedirect(url)
    response['Cache-Control'] = 'public, max-age=86400'
    return response


# ─── Чтение ──────────────────────────────────────────────────────────────────


@api('GET')
def bootstrap(request):
    return content.get_bootstrap(request.lang, request.tg_user, request.tg_data)


@api('GET')
def product(request, product_id):
    data = content.get_product(product_id, request.lang)
    if data is None:
        raise ApiError('not_found', 404)
    if request.tg_user:
        BotService.record_product_view(request.tg_user, product_id)
    return {'product': data}


@api('GET')
def news_list(request):
    try:
        page = max(1, min(int(request.GET.get('page', 1)), 1000))
    except ValueError:
        page = 1
    return content.get_news(request.lang, page)


@api('GET')
def news_item(request, news_id):
    data = content.get_news_item(news_id, request.lang)
    if data is None:
        raise ApiError('not_found', 404)
    return {'item': data}


# ─── Запись: общие проверки ──────────────────────────────────────────────────


def _payload(request) -> dict:
    try:
        data = json.loads(request.body or b'{}')
    except ValueError:
        raise ApiError('bad_request')
    if not isinstance(data, dict):
        raise ApiError('bad_request')
    return data


def _text(data, key: str, limit: int) -> str:
    value = data.get(key)
    if not value:
        return ''
    return re.sub(r'[\x00-\x08\x0b-\x1f]', '', str(value)).strip()[:limit]


def _int(data, key: str) -> int | None:
    try:
        value = int(data.get(key))
    except (TypeError, ValueError, OverflowError):
        return None
    return value if 0 <= value < 2 ** 31 else None


def normalize_phone(raw: str) -> str:
    """'90 123 45 67' → '+998901234567'. Пустая строка — номер неверный."""
    digits = re.sub(r'\D', '', raw or '')
    if len(digits) == 9:
        digits = '998' + digits
    if digits.startswith('998') and len(digits) != 12:
        return ''
    return f'+{digits}' if 10 <= len(digits) <= 15 else ''


def _throttle(user) -> None:
    key = f'miniapp_write_{user.telegram_id}'
    cache.add(key, 0, _WRITE_WINDOW)
    try:
        count = cache.incr(key)
    except ValueError:      # ключ истёк между add и incr
        count = 1
    if count > _WRITE_LIMIT:
        raise ApiError('too_many', 429)


def _save_contact(request, data: dict) -> None:
    """
    Имя, телефон и регион приходят вместе с заявкой и сохраняются в профиль —
    отдельная регистрация не нужна. Без имени, телефона и региона заявка не создаётся.
    """
    user = request.tg_user
    fields = {}
    if 'name' in data:
        name = content.clean(_text(data, 'name', 100))
        if len(name) < 2:
            raise ApiError('name', field='name')
        fields['first_name'] = name
    if 'phone' in data:
        phone = normalize_phone(_text(data, 'phone', 40))
        if not phone:
            raise ApiError('phone', field='phone')
        fields['phone'] = phone
    if 'region' in data:
        region = _text(data, 'region', 100)
        if region not in REGION_LABELS:
            raise ApiError('region', field='region')
        fields['region'] = region

    if not fields.get('first_name', user.first_name):
        raise ApiError('name', field='name')
    if not fields.get('phone', user.phone):
        raise ApiError('phone', field='phone')
    if not fields.get('region', user.region):
        raise ApiError('region', field='region')
    if fields:
        for key, value in fields.items():
            setattr(user, key, value)
        user.save(update_fields=[*fields, 'last_active'])


def _get_product(data: dict, required: bool = True) -> Product | None:
    product_id = _int(data, 'product_id')
    obj = Product.objects.filter(id=product_id, is_active=True).first() if product_id else None
    if obj is None and required:
        raise ApiError('product', field='product_id')
    return obj


def _title(obj: Product | None) -> str:
    """Название для менеджера — по-русски, независимо от языка клиента."""
    return content.clean(_field(obj, 'title', 'ru'))[:200] if obj else ''


def _create_lead(user, title: str, message: str, campaign: str) -> None:
    """Повтор той же заявки за две минуты (двойное нажатие, плохая сеть) — не новая заявка."""
    if ContactForm.objects.filter(
        phone=user.phone, product=title, message=message,
        created_at__gte=timezone.now() - _DUPLICATE_WINDOW,
    ).exists():
        return
    created = BotService.create_lead({
        'name': user.first_name,
        'phone': user.phone,
        'region': user.region or '',
        'product_title': title,
        'message': message,
    }, utm_campaign=campaign)
    if created is None:
        raise ApiError('server', 500)


def _me(request) -> dict:
    return {
        'user': content.get_user(request.tg_user, request.tg_data),
        **content.get_user_lists(request.tg_user, request.lang),
    }


# ─── Запись ──────────────────────────────────────────────────────────────────


@api('POST', auth=True)
def lead(request):
    data = _payload(request)
    interest = _INTERESTS.get(_text(data, 'interest', 20))
    if not interest:
        raise ApiError('interest', field='interest')
    product_obj = _get_product(data, required=bool(data.get('product_id')))
    _throttle(request.tg_user)
    _save_contact(request, data)

    comment = _text(data, 'comment', 1000)
    message = interest + (f'\n{comment}' if comment else '')
    _create_lead(request.tg_user, _title(product_obj), message, 'miniapp_lead')
    return _me(request)


@api('POST', auth=True)
def leasing(request):
    data = _payload(request)
    product_obj = _get_product(data)
    down, term = _int(data, 'down'), _int(data, 'term')
    if not product_obj.final_price:
        raise ApiError('product', field='product_id')
    if down not in leasing_calc.DOWN_OPTIONS or term not in leasing_calc.TERM_OPTIONS:
        raise ApiError('bad_request')
    _throttle(request.tg_user)
    _save_contact(request, data)

    # цифры считает сервер: присланным с телефона верить нельзя
    calc = leasing_calc.calculate(int(product_obj.final_price), down, term)

    def fmt(n):
        return f'{n:,}'.replace(',', ' ')

    message = (
        f"Лизинг\n"
        f"Модель: {_title(product_obj)}\n"
        f"Цена: {fmt(calc['price'])} сум\n"
        f"Взнос: {calc['down_pct']}% ({fmt(calc['down_payment'])} сум)\n"
        f"Срок: {term} мес\n"
        f"Ставка: {calc['annual_rate'] * 100:.1f}%\n"
        f"Платёж: {fmt(calc['monthly_payment'])} сум/мес"
    )
    _create_lead(request.tg_user, _title(product_obj), message, 'miniapp_leasing')
    return _me(request)


@api('POST', auth=True)
def test_drive(request):
    data = _payload(request)
    product_obj = _get_product(data)

    dealer = Dealer.objects.filter(id=_int(data, 'dealer_id'), is_active=True).first()
    if dealer is None:
        raise ApiError('dealer', field='dealer_id')
    try:
        day = date.fromisoformat(str(data.get('date')))
    except ValueError:
        raise ApiError('date', field='date')
    now = timezone.localtime()
    if not now.date() <= day <= now.date() + timedelta(days=content.TD_DAYS):
        raise ApiError('date', field='date')
    slot = data.get('time')
    if slot not in TEST_DRIVE_TIME_SLOTS or (
        day == now.date() and slot <= now.strftime('%H:%M')
    ):
        raise ApiError('time', field='time')

    _throttle(request.tg_user)
    _save_contact(request, data)
    user = request.tg_user
    created, error = BotService.create_test_drive_lead({
        'telegram_id': user.telegram_id,
        'product_id': product_obj.id,
        'product_title': _title(product_obj),
        'name': user.first_name,
        'phone': user.phone,
        'region': user.region or dealer.city,
        'city': dealer.city,
        'dealer_id': dealer.id,
        'preferred_date': day.strftime('%d.%m.%Y'),
        'preferred_time': slot,
    })
    if error == 'has_active':
        raise ApiError('has_active', 409)
    if created is None:
        raise ApiError('server', 500)
    return _me(request)


@api('POST', auth=True)
def test_drive_cancel(request):
    if not BotService.cancel_test_drive(_int(_payload(request), 'id') or 0, request.tg_user):
        raise ApiError('not_found', 404)
    return _me(request)


@api('POST', auth=True)
def partner(request):
    data = request.POST
    offer_type = data.get('offer_type')
    if offer_type not in dict(PartnerApplication.OFFER_TYPE_CHOICES):
        raise ApiError('offer_type', field='offer_type')
    full_name = _text(data, 'full_name', 200)
    if len(full_name) < 2:
        raise ApiError('name', field='full_name')
    company = _text(data, 'company', 200)
    if len(company) < 2:
        raise ApiError('company', field='company')
    contact = _text(data, 'contact', 100)
    if not re.fullmatch(r'@\w{3,}', contact):
        contact = normalize_phone(contact)
        if not contact:
            raise ApiError('contact', field='contact')

    upload = request.FILES.get('file')
    if upload:
        if upload.size > _MAX_FILE:
            raise ApiError('file_size', field='file')
        magic = _FILE_MAGIC.get(Path(upload.name).suffix.lower())
        if not magic or not upload.read(8).startswith(magic):
            raise ApiError('file_type', field='file')
        upload.seek(0)

    _throttle(request.tg_user)
    app = BotService.create_partner_application({
        'full_name': full_name,
        'company': company,
        'contact': contact,
        'offer_type': offer_type,
        'telegram_id': request.tg_user.telegram_id,
    }, upload)
    if app is None:
        raise ApiError('server', 500)


@api('POST', auth=True)
def profile(request):
    _save_contact(request, _payload(request))
    return _me(request)


@api('POST', auth=True)
def language(request):
    lang = normalize_language(_payload(request).get('language'))
    if not lang:
        raise ApiError('bad_request')
    request.tg_user.language = lang
    request.tg_user.save(update_fields=['language', 'last_active'])


@api('POST', auth=True)
def wishlist(request):
    data = _payload(request)
    if data.get('on'):
        ProductWishlist.objects.get_or_create(user=request.tg_user, product=_get_product(data))
    else:
        ProductWishlist.objects.filter(
            user=request.tg_user, product_id=_int(data, 'product_id'),
        ).delete()
    return {'wishlist': content.get_user_lists(request.tg_user, request.lang)['wishlist']}
