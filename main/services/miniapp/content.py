"""Данные для экранов мини-аппа. Только чтение; заявки — в views_miniapp.py."""
import re
from datetime import timedelta

from bs4 import BeautifulSoup
from django.utils import timezone

from main.models import (
    BotMenuItem,
    News,
    PartnerApplication,
    Product,
    Promotion,
    REGION_CHOICES,
    REGION_LABELS,
)
from main.services.miniapp.images import CARD, FULL, image_url
from main.services.telegram import leasing_calc
from main.services.telegram.bot_service import (
    PARAM_CATEGORY_LABELS,
    PRODUCT_CATEGORIES,
    PRODUCT_SUBCATEGORIES,
    TEST_DRIVE_TIME_SLOTS,
    BotService,
    _field,
    _q_promotion_active,
)

TD_DAYS = 14
NEWS_PAGE = 10


def clean(text) -> str:
    return re.sub(r'\s+', ' ', text or '').strip()


def _lines(text) -> str:
    return re.sub(r'<br\s*/?>', '\n', text or '').strip()


# ─── Каталог ─────────────────────────────────────────────────────────────────


def _product_card(p: Product, lang: str) -> dict:
    return {
        'id':         p.id,
        'title':      clean(_field(p, 'title', lang)),
        'slug':       p.slug,
        'category':   p.category,
        'platform':   p.categories or '',
        'year':       p.slider_year or '',
        'price':      int(p.final_price) if p.final_price else None,
        'price_old':  int(p.price) if p.has_discount else None,
        'price_from': p.price_is_from,
        'specs':      [v for s in p.card_specs.all() if (v := clean(_field(s, 'value', lang)))],
        'image':      image_url(p.card_image or p.main_image, CARD, trim=True),
    }


def get_products(lang: str) -> list[dict]:
    qs = (
        Product.objects.filter(is_active=True)
        .prefetch_related('card_specs')
        .order_by('order', 'title')
    )
    return [_product_card(p, lang) for p in qs]


def get_product(product_id: int, lang: str) -> dict | None:
    p = (
        Product.objects.filter(id=product_id, is_active=True)
        .prefetch_related('card_specs', 'features', 'parameters', 'gallery')
        .first()
    )
    if p is None:
        return None

    groups: dict[str, list[str]] = {}
    for param in p.parameters.all():
        if text := clean(_field(param, 'text', lang)):
            groups.setdefault(param.category, []).append(text)
    order = list(PARAM_CATEGORY_LABELS)

    images = [image_url(p.main_image or p.card_image, FULL, trim=True)]
    images += [image_url(g.image, FULL, trim=True) for g in p.gallery.all()]

    return {
        **_product_card(p, lang),
        'images': [url for url in images if url],
        'features': [v for f in p.features.all() if (v := clean(_field(f, 'name', lang)))],
        'params': [
            {
                'label': PARAM_CATEGORY_LABELS.get(key, {}).get(lang, key),
                'items': groups[key],
            }
            for key in sorted(groups, key=lambda k: order.index(k) if k in order else 99)
        ],
    }


# ─── Новости и акции ─────────────────────────────────────────────────────────

_ALLOWED_TAGS = {
    'p', 'br', 'strong', 'b', 'em', 'i', 'u', 'ul', 'ol', 'li', 'a',
    'h2', 'h3', 'h4', 'blockquote', 'table', 'thead', 'tbody', 'tr', 'td', 'th', 'img',
}
_DROP_TAGS = [
    'script', 'style', 'iframe', 'object', 'embed', 'form', 'svg', 'math',
    'noscript', 'template',
]
_SAFE_URL = re.compile(r'https?://|/(?![/\\])', re.I)


def sanitize_html(html: str) -> str:
    """HTML из редактора админки: только простая разметка, без стилей и скриптов."""
    soup = BeautifulSoup(html or '', 'html.parser')
    for tag in soup(_DROP_TAGS):
        tag.decompose()
    for tag in soup.find_all(True):
        if tag.name not in _ALLOWED_TAGS:
            tag.unwrap()
            continue
        attr = {'a': 'href', 'img': 'src'}.get(tag.name)
        url = (tag.get(attr) or '').strip() if attr else ''
        tag.attrs = {}
        if attr and _SAFE_URL.match(url):
            tag[attr] = url
    return str(soup)


def _news_card(n: News, lang: str) -> dict:
    return {
        'id':    n.id,
        'title': clean(_field(n, 'title', lang)),
        'desc':  clean(_field(n, 'desc', lang)),
        'date':  n.created_at.isoformat(),
        'slug':  n.slug,
        'image': image_url(n.preview_image, CARD),
    }


def get_news(lang: str, page: int = 1) -> dict:
    qs = News.objects.filter(is_active=True).order_by('-order', '-created_at', '-id')
    start = (page - 1) * NEWS_PAGE
    rows = list(qs[start:start + NEWS_PAGE + 1])
    return {
        'items': [_news_card(n, lang) for n in rows[:NEWS_PAGE]],
        'has_more': len(rows) > NEWS_PAGE,
    }


def get_news_item(news_id: int, lang: str) -> dict | None:
    n = News.objects.filter(id=news_id, is_active=True).prefetch_related('blocks').first()
    if n is None:
        return None
    blocks = []
    for b in n.blocks.all():
        block = {'type': b.block_type, 'title': clean(_field(b, 'title', lang))}
        if b.block_type == 'text':
            block['html'] = sanitize_html(_field(b, 'text', lang))
        elif b.block_type == 'image':
            block['url'] = image_url(b.image, FULL)
        elif b.block_type == 'video':
            block['url'] = b.video_file.url if b.video_file else ''
        elif b.block_type == 'youtube':
            block['url'] = b.youtube_url or ''
        if block.get('html') or block.get('url') or block['title']:
            blocks.append(block)
    return {**_news_card(n, lang), 'image': image_url(n.preview_image, FULL), 'blocks': blocks}


def get_promotions(lang: str) -> list[dict]:
    today = timezone.localdate()
    qs = Promotion.objects.filter(_q_promotion_active()).order_by('-priority', '-created_at')
    return [
        {
            'id':          p.id,
            'title':       clean(_field(p, 'title', lang)),
            'description': BeautifulSoup(
                _field(p, 'description', lang), 'html.parser',
            ).get_text('\n').strip(),
            'button':      _field(p, 'button_text', lang),
            'link':        p.link or '',
            'days_left': (
                (timezone.localtime(p.end_date).date() - today).days if p.end_date else None
            ),
            'image':       image_url(p.image, FULL),
        }
        for p in qs
    ]


# ─── Дилеры, контакты, пользователь ──────────────────────────────────────────


def get_dealers(lang: str) -> list[dict]:
    return [
        {
            'id':      d['id'],
            'name':    clean(d['name']),
            'city':    d['city'],
            'address': clean(d['address']),
            'phone':   d['phone'] or '',
            'hours':   _lines(d['working_hours']),
            'map_url': d['map_url'] if d['latitude'] and d['longitude'] else '',
        }
        for d in BotService.get_dealers(lang)
    ]


def get_contacts(lang: str) -> dict:
    c = BotService.get_contacts()
    # в админке часть соцсетей может быть заполнена чужой ссылкой-заглушкой
    socials = [
        ('Telegram', c.telegram_channel, 't.me'),
        ('Instagram', c.instagram, 'instagram.'),
        ('YouTube', c.youtube, 'youtu'),
        ('Facebook', c.facebook, 'facebook.'),
        ('LinkedIn', c.linkedin, 'linkedin.'),
    ]
    return {
        'phones':  [p for p in (c.phone_main, c.phone_secondary) if p],
        'email':   c.email or '',
        'address': getattr(c, f'address_{lang}', None) or c.address_ru or '',
        'hours':   _lines(getattr(c, f'working_hours_{lang}', None) or c.working_hours_ru),
        'map_url': c.map_url or '',
        'website': c.website or '',
        'socials': [{'label': n, 'url': u} for n, u, host in socials if u and host in u],
    }


def get_user(user, tg=None) -> dict | None:
    if user is None:
        return None
    return {
        'name':       user.first_name or '',
        'phone':      user.phone or '',
        'region':     user.region or '',
        'registered': BotService.is_registration_complete(user),
        'tg_name':    getattr(tg, 'first_name', '') or '',
    }


def get_user_lists(user, lang: str) -> dict:
    """Избранное, просмотры и активный тест-драйв — для главной и профиля."""
    if user is None:
        return {'wishlist': [], 'recent': [], 'test_drive': None}
    td = BotService.get_active_test_drive(user)
    return {
        'wishlist': [i['id'] for i in BotService.get_wishlist(user, lang)],
        'recent':   [i['id'] for i in BotService.get_recent_views(user, lang, limit=8)],
        'test_drive': td and {
            'id':         td.id,
            'product_id': td.product_id,
            'title':      clean(_field(td.product, 'title', lang)) if td.product else '',
            'date':       td.preferred_date.isoformat(),
            'time':       td.preferred_time,
            'dealer':     clean(td.dealer.name) if td.dealer else '',
            'status':     td.status,
        },
    }


# ─── Стартовый пакет ─────────────────────────────────────────────────────────


def get_bootstrap(lang: str, user, tg) -> dict:
    config = BotService.get_config()
    today = timezone.localdate()

    return {
        'lang': lang,
        'user': get_user(user, tg),
        **get_user_lists(user, lang),
        # раздел, выключенный в «Бот — Меню», скрыт и в приложении
        'hidden': list(
            BotMenuItem.objects.filter(is_active=False).values_list('key', flat=True)
        ),
        'products':   get_products(lang),
        'categories': {k: v[lang] for k, v in PRODUCT_CATEGORIES.items()},
        'platforms':  {k: v[lang] for k, v in PRODUCT_SUBCATEGORIES.items()},
        'dealers':    get_dealers(lang),
        'promotions': get_promotions(lang),
        'news':       get_news(lang)['items'][:5],
        'faq': [
            {'q': clean(i['question']), 'a': sanitize_html(i['answer'])}
            for i in BotService.get_faq_items(lang)
        ],
        'contacts': get_contacts(lang),
        'regions': [
            {'key': key, 'label': REGION_LABELS.get(key, {}).get(lang, name)}
            for key, name in REGION_CHOICES
        ],
        'leasing': {
            'rates': leasing_calc.RATES,
            'downs': leasing_calc.DOWN_OPTIONS,
            'terms': leasing_calc.TERM_OPTIONS,
            'extra': leasing_calc.EXTRA_SHARE,
        },
        'td': {
            'dates': [(today + timedelta(days=i)).isoformat() for i in range(TD_DAYS + 1)],
            'slots': TEST_DRIVE_TIME_SLOTS,
            'now':   timezone.localtime().strftime('%H:%M'),
        },
        'partner_types': [key for key, _ in PartnerApplication.OFFER_TYPE_CHOICES],
        'catalog_pdf':   config.catalog_file.url if config.catalog_file else '',
        'site_url':      config.site_url.rstrip('/'),
        'bot_username':  (config.bot_username or '').lstrip('@'),
    }
