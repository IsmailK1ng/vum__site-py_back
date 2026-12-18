"""Импорт остатков из JS и «Выставить все на продажу» в админке запчастей."""
import json

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from main.models import SparePart, SparePartType, StockMovement
from main.utils.js_stock import parse_js_stock


def js(items, meta=None):
    return ('export const meta = %s;\n\nexport const items = [\n%s\n];\n' % (
        json.dumps(meta or {'date': '2026-12-16', 'warehouse': 'Склад'}, ensure_ascii=False),
        ',\n'.join(json.dumps(i, ensure_ascii=False) for i in items),
    ))


class StockImportTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser('admin', 'a@a.uz', 'x'))
        self.type = SparePartType.objects.create(name='Тест', name_ru='Тест')

    def part(self, code, qty=0, price=100, active=False):
        return SparePart.objects.create(part_number=code, name=code, name_ru=code, type=self.type,
                                        quantity=qty, price=price, is_active=active)

    def upload(self, items, text=None):
        data = (text if text is not None else js(items)).encode('utf-8')
        return self.client.post(reverse('admin:main_sparepart_import_stock'),
                                {'stock_file': SimpleUploadedFile('astatka.js', data)})

    def test_only_quantity_changes_and_rerun_is_noop(self):
        a, b, other = self.part('A-1', qty=3, price=500, active=True), self.part('B-2'), self.part('C-3', qty=9)
        before = SparePart.objects.filter(pk=a.pk).values().get()
        items = [{'code': 'A-1', 'name': 'другое название', 'qty': 7}, {'code': 'B-2', 'qty': 4},
                 {'code': 'B-2', 'qty': 1}, {'code': 'NEW-9', 'qty': 5}]

        result = self.upload(items).context['result']

        after = SparePart.objects.filter(pk=a.pk).values().get()
        self.assertEqual(after.pop('quantity'), 7)
        before.pop('quantity')
        self.assertEqual(after, before)
        b.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual((b.quantity, b.is_active, other.quantity), (5, False, 9))   # повторы сложены
        self.assertEqual(SparePart.objects.count(), 3)                              # NEW-9 не создан
        self.assertEqual(result['missing'], ['NEW-9 — 5 шт'])
        self.assertEqual(result['repeats'], ['B-2: 4 + 1 = 5'])
        self.assertEqual(sorted(StockMovement.objects.values_list('delta', flat=True)), [4, 5])

        again = self.upload(items).context['result']
        self.assertEqual((again['changed'], StockMovement.objects.count()), ([], 2))

    def test_lookalike_code_matches_one_part_only(self):
        a = self.part('D9069M')                 # латинская M
        self.part('AB 1'), self.part('ab1')     # два похожих — не угадываем
        result = self.upload([{'code': 'D9069М', 'qty': 6}, {'code': 'AB1', 'qty': 2}]).context['result']
        a.refresh_from_db()
        self.assertEqual(a.quantity, 6)
        self.assertEqual(len(result['similar']), 1)
        self.assertEqual(result['missing'], ['AB1 — 2 шт'])

    def test_codes_split_or_cut_by_warehouse_export(self):
        for code, name in (('GB/T 91-5X40', 'Открытый палец'), ('3501407-DR560-B', 'Пластина'),
                           ('198906K', 'Фзел'), ('3704110-1CA0/A', 'Сборка ключа'),
                           ('Q43034', 'Другая деталь')):
            SparePart.objects.create(part_number=code, name=name, name_ru=name, type=self.type, price=1)
        rows = [('GB/T', '91-5X40 Открытый палец Open pin'), ('3501407-DR560', 'BПластина Friction'),
                ('198906K-Узел', 'упорного подшипника'), ('3704110-1CA0', 'Сборка ключа Key'),
                ('Q4303', 'Кольцо')]       # начало артикула совпало, название — нет

        result = self.upload([{'code': c, 'name': n, 'qty': 3} for c, n in rows]).context['result']

        self.assertEqual(result['missing'], ['Q4303 — 3 шт'])
        self.assertEqual(len(result['similar']), 4)
        self.assertEqual(SparePart.objects.filter(quantity=3).count(), 4)

    def test_bad_file_and_bad_rows(self):
        self.part('A-1', qty=3)
        for text in ('hello', 'export const items = [ {oops} ];'):
            self.assertIn('error', self.upload([], text=text).context)
        result = self.upload([{'code': 'A-1', 'qty': -1}, {'code': 'A-1', 'qty': '5'}, {'code': 'A-1', 'qty': 2}])
        self.assertEqual(len(result.context['result']['bad']), 2)
        self.assertEqual(SparePart.objects.get().quantity, 2)

    def test_parser_accepts_trailing_comma(self):
        self.assertEqual(parse_js_stock('export const items = [{"code":"x","qty":1},];')[1], [('x', 1, '')])

    def test_publish_all(self):
        priced, free = self.part('P', price=10), self.part('F', price=0)
        url = reverse('admin:main_sparepart_publish_all')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertFalse(SparePart.objects.filter(is_active=True).exists())   # GET ничего не меняет

        self.client.post(url, {'mode': 'priced'})
        priced.refresh_from_db()
        free.refresh_from_db()
        self.assertEqual((priced.is_active, free.is_active), (True, False))

        self.client.post(url, {'mode': 'all'})
        free.refresh_from_db()
        self.assertTrue(free.is_active)

    def test_needs_permission(self):
        self.client.force_login(User.objects.create_user('staff', password='x', is_staff=True))
        for name in ('import_stock', 'publish_all'):
            self.assertEqual(self.client.post(reverse(f'admin:main_sparepart_{name}'), {'mode': 'all'}).status_code, 403)

    def test_buttons_on_list(self):
        page = self.client.get(reverse('admin:main_sparepart_changelist'))
        self.assertContains(page, reverse('admin:main_sparepart_import_stock'))
        self.assertContains(page, reverse('admin:main_sparepart_publish_all'))
