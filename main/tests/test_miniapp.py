"""
Мини-апп: подпись Telegram, формы и защита от мусора.

Запуск: python manage.py test main.tests.test_miniapp -v 2
"""
import hashlib
import hmac
import json
import shutil
import tempfile
import time
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlencode

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from main.models import (
    ContactForm,
    PartnerApplication,
    ProductWishlist,
    TelegramUser,
    TestDriveRequest,
)
from main.services.miniapp.content import sanitize_html
from main.services.telegram import leasing_calc
from main.views_miniapp import normalize_phone

from .test_bot_service import make_bot_config, make_dealer, make_product

TOKEN = '123456:test-token'
UID = 777000
API = '/api/miniapp/'


def init_data(token=TOKEN, age=0, uid=UID, name='Алишер'):
    data = {
        'auth_date': str(int(time.time()) - age),
        'user': json.dumps({'id': uid, 'first_name': name, 'language_code': 'ru'}),
    }
    check = '\n'.join(f'{k}={v}' for k, v in sorted(data.items()))
    key = hmac.new(b'WebAppData', token.encode(), hashlib.sha256).digest()
    data['hash'] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


class MiniAppTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        make_bot_config(bot_token=TOKEN)
        self.product = make_product(price=500_000_000)
        self.dealer = make_dealer()
        for target in ('_fire_and_forget', 'notify_partner_application'):
            patcher = patch(f'main.services.telegram.bot_service.BotService.{target}')
            setattr(self, target.lstrip('_'), patcher.start())
            self.addCleanup(patcher.stop)

    def get(self, path, auth=True):
        headers = {'X-Telegram-Init-Data': init_data()} if auth else {}
        return self.client.get(API + path, headers=headers)

    def post(self, path, data, raw=None):
        raw = init_data() if raw is None else raw
        return self.client.post(
            API + path, json.dumps(data), content_type='application/json',
            headers={'X-Telegram-Init-Data': raw} if raw else {},
        )

    def assertApiError(self, response, status, code):
        self.assertEqual((response.status_code, response.json()['error']), (status, code))

    def user(self):
        return TelegramUser.objects.get(telegram_id=UID)


class AuthTests(MiniAppTestCase):
    def test_guest_reads_but_cannot_write(self):
        self.assertEqual(self.get('bootstrap/', auth=False).status_code, 200)
        for path in ('lead/', 'leasing/', 'test-drive/', 'test-drive/cancel/', 'partner/',
                     'profile/', 'language/', 'wishlist/'):
            with self.subTest(path):
                self.assertApiError(self.post(path, {}, raw=''), 401, 'auth')
        self.assertFalse(TelegramUser.objects.exists())

    def test_bad_signature(self):
        tampered = init_data().replace(str(UID), '1')
        for raw in (tampered, init_data(token='1:other'), 'garbage'):
            self.assertApiError(self.post('profile/', {}, raw=raw), 401, 'auth')
        self.assertFalse(TelegramUser.objects.exists())

    def test_expired(self):
        self.assertApiError(self.post('profile/', {}, raw=init_data(age=25 * 3600)), 401, 'auth_expired')

    def test_maintenance(self):
        make_bot_config(bot_token=TOKEN, is_active=False)
        cache.clear()
        self.assertApiError(self.get('bootstrap/'), 503, 'maintenance')

    def test_telegram_id_in_body_is_ignored(self):
        self.post('profile/', {'telegram_id': 1, 'name': 'Али', 'phone': '901234567', 'region': 'tashkent_city'})
        self.assertEqual(self.user().phone, '+998901234567')
        self.assertEqual(TelegramUser.objects.count(), 1)


class LeadTests(MiniAppTestCase):
    body = {'interest': 'buy', 'name': 'Алишер', 'phone': '90 123 45 67',
            'region': 'tashkent_city'}

    def test_lead_created_once_and_profile_saved(self):
        body = {**self.body, 'product_id': self.product.id, 'comment': 'Нужен <срочно>'}
        for _ in range(2):      # двойное нажатие
            self.assertEqual(self.post('lead/', body).status_code, 200)
        lead = ContactForm.objects.get()
        self.assertEqual((lead.name, lead.phone), ('Алишер', '+998901234567'))
        self.assertEqual(lead.product, 'FAW Tiger V Test RU')
        self.assertIn('Нужен <срочно>', lead.message)
        self.assertEqual(self.user().phone, '+998901234567')
        self.fire_and_forget.assert_called_once()

    def test_validation(self):
        for patch_, code in (
            ({'phone': '123'}, 'phone'), ({'phone': ''}, 'phone'), ({'name': ' '}, 'name'),
            ({'interest': 'x'}, 'interest'), ({'product_id': 999999}, 'product'),
            ({'region': 'mars'}, 'region'), ({'region': ''}, 'region'),
        ):
            with self.subTest(patch_):
                self.assertApiError(self.post('lead/', {**self.body, **patch_}), 400, code)
        self.assertFalse(ContactForm.objects.exists())

    def test_no_contacts_no_lead(self):
        self.assertEqual(self.post('lead/', {'interest': 'buy'}).status_code, 400)
        self.assertFalse(ContactForm.objects.exists())

    def test_region_is_required_and_remembered(self):
        body = {k: v for k, v in self.body.items() if k != 'region'}
        self.assertApiError(self.post('lead/', body), 400, 'region')
        self.assertFalse(ContactForm.objects.exists())
        self.assertEqual(self.post('lead/', self.body).status_code, 200)
        self.assertEqual(ContactForm.objects.get().region, 'tashkent_city')
        # второй раз регион берётся из профиля
        self.assertEqual(self.post('lead/', {'interest': 'price'}).status_code, 200)

    def test_rate_limit(self):
        for i in range(10):
            self.assertEqual(self.post('lead/', {**self.body, 'comment': str(i)}).status_code, 200)
        self.assertApiError(self.post('lead/', {**self.body, 'comment': 'x'}), 429, 'too_many')

    def test_malformed_body(self):
        for raw in ('{', '[]', '"x"'):
            response = self.client.post(API + 'lead/', raw, content_type='application/json',
                                        headers={'X-Telegram-Init-Data': init_data()})
            self.assertApiError(response, 400, 'bad_request')

    def test_leasing_numbers_come_from_server(self):
        body = {'name': 'Алишер', 'phone': '901234567', 'region': 'tashkent_city', 'product_id': self.product.id,
                'down': 30, 'term': 24, 'monthly_payment': 1}
        self.assertEqual(self.post('leasing/', body).status_code, 200)
        calc = leasing_calc.calculate(int(self.product.final_price), 30, 24)
        payment = f"{calc['monthly_payment']:,}".replace(',', ' ')
        self.assertIn(f'Платёж: {payment} сум/мес', ContactForm.objects.get().message)
        self.assertApiError(self.post('leasing/', {**body, 'down': 5}), 400, 'bad_request')


class TestDriveTests(MiniAppTestCase):
    def body(self, **kwargs):
        day = timezone.localdate() + timedelta(days=2)
        return {'name': 'Алишер', 'phone': '901234567', 'region': 'tashkent_city', 'product_id': self.product.id,
                'dealer_id': self.dealer.id, 'date': day.isoformat(), 'time': '10:00', **kwargs}

    def test_book_second_refused_cancel(self):
        self.assertEqual(self.post('test-drive/', self.body()).status_code, 200)
        booking = TestDriveRequest.objects.get()
        self.assertEqual(booking.preferred_date, timezone.localdate() + timedelta(days=2))
        self.assertEqual(str(booking.preferred_time)[:5], '10:00')
        self.assertEqual(booking.dealer, self.dealer)

        self.assertApiError(self.post('test-drive/', self.body()), 409, 'has_active')
        stranger = init_data(uid=UID + 1)
        self.assertApiError(self.post('test-drive/cancel/', {'id': booking.id}, raw=stranger), 404, 'not_found')
        self.assertEqual(self.post('test-drive/cancel/', {'id': booking.id}).status_code, 200)
        self.assertEqual(self.post('test-drive/', self.body()).status_code, 200)

    def test_validation(self):
        today = timezone.localdate()
        for patch_, code in (
            ({'product_id': None}, 'product'), ({'dealer_id': 0}, 'dealer'),
            ({'date': (today - timedelta(days=1)).isoformat()}, 'date'),
            ({'date': (today + timedelta(days=365)).isoformat()}, 'date'),
            ({'date': 'завтра'}, 'date'), ({'time': '03:00'}, 'time'), ({'time': None}, 'time'),
        ):
            with self.subTest(patch_):
                self.assertApiError(self.post('test-drive/', self.body(**patch_)), 400, code)
        self.assertFalse(TestDriveRequest.objects.exists())


class PartnerTests(MiniAppTestCase):
    def setUp(self):
        super().setUp()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

    def send(self, **kwargs):
        data = {'offer_type': 'it', 'full_name': 'Алишер', 'company': 'ООО <Тест>',
                'contact': '@alisher', **kwargs}
        return self.client.post(API + 'partner/', data, headers={'X-Telegram-Init-Data': init_data()})

    def test_with_file(self):
        response = self.send(file=SimpleUploadedFile('kp.pdf', b'%PDF-1.4 test'))
        self.assertEqual(response.status_code, 200)
        app = PartnerApplication.objects.get()
        self.assertEqual((app.telegram_id, app.contact), (UID, '@alisher'))
        self.assertEqual(app.proposal_file.read(), b'%PDF-1.4 test')
        app.proposal_file.close()
        self.notify_partner_application.assert_called_once()

    def test_validation(self):
        for kwargs, code in (
            ({'offer_type': 'x'}, 'offer_type'), ({'company': ''}, 'company'),
            ({'contact': 'abc'}, 'contact'), ({'full_name': ''}, 'name'),
            ({'file': SimpleUploadedFile('kp.exe', b'MZ')}, 'file_type'),
            ({'file': SimpleUploadedFile('kp.pdf', b'<html>')}, 'file_type'),
        ):
            with self.subTest(code):
                self.assertApiError(self.send(**kwargs), 400, code)
        self.assertFalse(PartnerApplication.objects.exists())


class MiscTests(MiniAppTestCase):
    def test_wishlist(self):
        response = self.post('wishlist/', {'product_id': self.product.id, 'on': True})
        self.assertEqual(response.json()['wishlist'], [self.product.id])
        self.post('wishlist/', {'product_id': self.product.id, 'on': False})
        self.assertFalse(ProductWishlist.objects.exists())

    def test_language(self):
        self.assertEqual(self.post('language/', {'language': 'uz'}).status_code, 200)
        self.assertEqual(self.user().language, 'uz')
        self.assertEqual(self.post('language/', {'language': 'de'}).status_code, 400)

    def test_product_and_inactive(self):
        self.assertEqual(self.get(f'products/{self.product.id}/').status_code, 200)
        self.product.is_active = False
        self.product.save()
        self.assertApiError(self.get(f'products/{self.product.id}/'), 404, 'not_found')

    def test_page_opens_in_telegram_iframe(self):
        response = self.client.get('/miniapp/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('X-Frame-Options', response.headers)
        self.assertNotContains(response, TOKEN)

    def test_token_never_leaves_server(self):
        self.assertNotContains(self.get('bootstrap/'), TOKEN)

    def test_image_needs_signed_token(self):
        self.assertEqual(self.client.get(API + 'img/?t=../../.env').status_code, 400)

    def test_sanitize_html(self):
        html = sanitize_html(
            '<p style="x" onclick="a()">Да<script>alert(1)</script></p>'
            '<a href="javascript:alert(1)">x</a><a href="https://faw.uz">y</a>'
            '<img src="//evil.example/x.png" onerror="a()">'
        )
        self.assertIn('<p>Да</p>', html)
        self.assertIn('<a href="https://faw.uz">y</a>', html)
        for bad in ('script', 'onclick', 'onerror', 'evil'):
            self.assertNotIn(bad, html)

    def test_normalize_phone(self):
        for raw, expected in (
            ('90 123 45 67', '+998901234567'), ('+998 (90) 123-45-67', '+998901234567'),
            ('+7 999 123 45 67', '+79991234567'), ('99890123', ''), ('', ''), ('123', ''),
        ):
            self.assertEqual(normalize_phone(raw), expected)
