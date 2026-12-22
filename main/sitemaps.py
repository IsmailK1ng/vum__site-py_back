from datetime import datetime, timezone as dt_timezone
from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.utils import timezone
from .models import Product, News

# Дата последнего значимого изменения статических страниц.
# Не используем datetime.now() — иначе Google думает что страница постоянно меняется,
# и тратит crawl budget на лишнюю переиндексацию. Меняй вручную при значимом редизайне.
STATIC_PAGES_LASTMOD = datetime(2026, 1, 1, tzinfo=dt_timezone.utc)


class LanguageSpecificSitemap(Sitemap):
    # protocol динамический: https на проде, http в DEBUG (чтобы локальные тесты не выглядели как https://localhost)
    protocol = 'http' if settings.DEBUG else 'https'

    def __init__(self, language):
        self.language = language
        super().__init__()

    def _get_url_prefix(self):
        if self.language == 'uz':
            return ''
        return f'/{self.language}'


class StaticPagesSitemap(LanguageSpecificSitemap):

    def items(self):
        return [
            ('home', '/'),
            ('about', '/about/'),
            ('contact', '/contact/'),
            ('services', '/services/'),
            ('products', '/products/'),
            ('become_a_dealer', '/become-a-dealer/'),
            ('lizing', '/lizing/'),
            ('news', '/news/'),
            ('dealers', '/dealers/'),
            ('jobs', '/jobs/'),
        ]

    def location(self, item):
        name, path = item
        prefix = self._get_url_prefix()
        return f'{prefix}{path}'

    def lastmod(self, item):
        return STATIC_PAGES_LASTMOD


class CategorySitemap(LanguageSpecificSitemap):
    
    def items(self):
        return [
            ('shatakchi', 'Shatakchi (Tyagach)'),
            ('samosval', 'Samosvallar'),
            ('maxsus', 'Maxsus texnika'),
            ('furgon', 'Avtofurgonlar'),
            ('shassi', 'Shassilar'),
            ('tiger_v', 'Tiger V'),
            ('tiger_vh', 'Tiger VH'),
            ('tiger_vr', 'Tiger VR'),
        ]
    
    def location(self, item):
        category_slug, category_name = item
        prefix = self._get_url_prefix()
        return f'{prefix}/products/?category={category_slug}'
    
    def lastmod(self, item):
        category_slug, _ = item
        latest_product = Product.objects.filter(
            category=category_slug,
            is_active=True
        ).order_by('-updated_at').first()

        if latest_product:
            return latest_product.updated_at

        return STATIC_PAGES_LASTMOD


class ProductsSitemap(LanguageSpecificSitemap):

    def items(self):
        return Product.objects.filter(is_active=True)

    def location(self, obj):
        prefix = self._get_url_prefix()
        return f'{prefix}/products/{obj.slug}/'

    def lastmod(self, obj):
        from datetime import time
        if isinstance(obj.updated_at, datetime):
            return obj.updated_at
        return datetime.combine(obj.updated_at, time.min, tzinfo=timezone.get_current_timezone())


class NewsSitemap(LanguageSpecificSitemap):

    def items(self):
        return News.objects.filter(is_active=True)

    def location(self, obj):
        prefix = self._get_url_prefix()
        return f'{prefix}/news/{obj.slug}/'

    def lastmod(self, obj):
        from datetime import time
        if isinstance(obj.updated_at, datetime):
            return obj.updated_at
        return datetime.combine(obj.updated_at, time.min, tzinfo=timezone.get_current_timezone())


def get_sitemaps_for_language(language):
    return {
        'static': StaticPagesSitemap(language),
        'categories': CategorySitemap(language),
        'products': ProductsSitemap(language),
        'news': NewsSitemap(language),
    }