"""
Превью фотографий. Оригиналы в каталоге весят до 9 МБ — в телефоне их не открыть.

Превью (WebP) создаётся при первом запросе и лежит в media/miniapp/. Ссылка на
генератор подписана: попросить сжать произвольный файл с сервера нельзя.
"""
import hashlib
import logging
import os
import tempfile
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.urls import reverse

logger = logging.getLogger('django')

CACHE_DIR = 'miniapp'
CARD, FULL = 640, 1280
_SALT = 'main.miniapp.image'


def _cache_name(name: str, width: int, trim: bool) -> str | None:
    try:
        stat = (Path(settings.MEDIA_ROOT) / name).stat()
    except OSError:
        return None
    key = f'{name}|{stat.st_mtime_ns}|{stat.st_size}|{width}|{int(trim)}'
    return f'{CACHE_DIR}/{hashlib.sha1(key.encode()).hexdigest()}.webp'


def image_url(field, width: int = CARD, trim: bool = False) -> str:
    """URL превью. trim — срезать прозрачные поля, чтобы машины были одного размера."""
    if not field:
        return ''
    cached = _cache_name(field.name, width, trim)
    if cached is None:
        return ''
    if (Path(settings.MEDIA_ROOT) / cached).exists():
        return f'{settings.MEDIA_URL}{cached}'
    token = signing.dumps([field.name, width, trim], salt=_SALT, compress=True)
    return f"{reverse('miniapp_image')}?t={token}"


def build(token: str) -> str:
    """Создаёт превью и возвращает его URL; при сбое — URL оригинала."""
    name, width, trim = signing.loads(token, salt=_SALT)
    root = Path(settings.MEDIA_ROOT)
    original = f'{settings.MEDIA_URL}{name}'
    cached = _cache_name(name, width, trim)
    if cached is None:
        return original

    target = root / cached
    if not target.exists():
        tmp = None
        try:
            from PIL import Image, ImageOps

            target.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(root / name) as source:
                img = ImageOps.exif_transpose(source)
                has_alpha = 'A' in img.getbands() or 'transparency' in img.info
                img = img.convert('RGBA' if has_alpha else 'RGB')
            if trim and has_alpha:
                # порог отсекает мягкую тень и случайные полупрозрачные точки
                box = img.getchannel('A').point(lambda a: 255 if a > 60 else 0).getbbox()
                if box:
                    img = img.crop(box)
            img.thumbnail((width, width), Image.LANCZOS)
            # через временный файл: параллельный запрос не увидит половину картинки
            fd, tmp = tempfile.mkstemp(dir=target.parent, suffix='.tmp')
            with os.fdopen(fd, 'wb') as fh:
                img.save(fh, 'WEBP', quality=82, method=4)
            os.chmod(tmp, 0o644)  # mkstemp даёт 0600 — nginx не прочитает
            os.replace(tmp, target)
        except Exception as exc:
            logger.warning('miniapp image failed %s: %s', name, exc)
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
            return original
    return f'{settings.MEDIA_URL}{cached}'
