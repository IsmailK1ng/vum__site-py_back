"""
Django settings for myproject project.
"""

from pathlib import Path
from decouple import config
from django.utils.translation import gettext_lazy as _
import os

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY')
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1,localhost').split(',')

# ============ ПРИЛОЖЕНИЯ ============

INSTALLED_APPS = [
    'modeltranslation',
    'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'ckeditor',
    
    # Third party
    'rest_framework',
    'drf_spectacular',
    'nested_admin',
    'django_filters',
    'corsheaders',
    'reversion',
    
    'main',  
    'kg',    
]

# ============ REST FRAMEWORK ============

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

# ============ ЯЗЫКОВЫЕ НАСТРОЙКИ ============

LANGUAGE_CODE = 'uz'

USE_I18N = True
USE_L10N = True
USE_TZ = True

LANGUAGES = [
    ('uz', _("O'zbek")),
    ('ru', _("Русский")),
    ('en', _("English")),
    ('ky', _("Кыргызский")),
]

MODELTRANSLATION_DEFAULT_LANGUAGE = 'uz'
# Порядок здесь = порядок табов в админке TabbedTranslationAdmin.
# Первый язык = активный по умолчанию. RU первый — чтоб не кликать каждый раз.
# На URL-роутинг и базовое поле (без суффикса) НЕ влияет.
MODELTRANSLATION_LANGUAGES = ('ru', 'uz', 'en')
MODELTRANSLATION_FALLBACK_LANGUAGES = {
    'default': (),
}

USE_THOUSAND_SEPARATOR = True
NUMBER_GROUPING = 3

# ============ JAZZMIN НАСТРОЙКИ ============

JAZZMIN_SETTINGS = {
    "site_header": "FAW Admin",
    "site_brand": "VUM",
    "site_logo": "images/logo-vum.png",
    "site_icon": "admin-app/icon-192.png",
    "welcome_sign": "Добро пожаловать в админку VUM",
    "search_model": ["auth.User"],
    "copyright": "VUM",
    "show_sidebar": True,
    "navigation_expanded": False,
    "show_ui_builder": False,
    "custom_css": "css/custom_admin.css",
    "language_chooser": False,
    "show_language_switcher": False,
    
    "topmenu_links": [
        {"name": "Сайт UZ", "url": "https://faw.uz", "new_window": True},
        {"name": "Сайт KG", "url": "https://faw.kg", "new_window": True},
    ],
    
    "icons": {
        "auth": "fas fa-users-cog",
        "auth.user": "fas fa-user",
        "auth.Group": "fas fa-users",
        
        "main": "fas fa-globe",
        "main.News": "fas fa-newspaper",
        "main.Product": "fas fa-truck",
        "main.ParentModel": "fas fa-layer-group",
        "main.FeatureIcon": "fas fa-icons",
        "main.BecomeADealerPage": "fas fa-file-contract",
        "main.ContactForm": "fas fa-envelope",
        "main.BecomeADealerApplication": "fas fa-handshake",
        "main.Vacancy": "fas fa-briefcase",
        "main.JobApplication": "fas fa-file-pdf",
        "main.Dealer": "fas fa-store",
        "main.DealerService": "fas fa-cogs",
        
        "kg": "fas fa-mountain",
        "kg.KGVehicle": "fas fa-truck",
        "kg.KGFeedback": "fas fa-comment-dots",
        "kg.KGHeroSlide": "fas fa-images",
        "kg.IconTemplate": "fas fa-icons",
    },
    
    "order_with_respect_to": [
        "main",
        "kg",
        "auth",
    ],
    
    "custom_links": {
        "main": [{
            "name": "FAW Узбекистан",
            "url": "https://faw.uz",
            "icon": "fas fa-flag",
            "new_window": True
        }],
        "kg": [{
            "name": "FAW Кыргызстан", 
            "url": "https://faw.kg",
            "icon": "fas fa-mountain",
            "new_window": True
        }]
    },
    
    "hide_models": [],
    "usermenu_links": [
        {"model": "auth.user"}
    ],
}

JAZZMIN_UI_TWEAKS = {
    "navbar": "navbar-dark",
    "sidebar": "sidebar-dark-primary",
    "brand_small_text": False,
}

# ============ MIDDLEWARE ============

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'myproject.middleware.WWWRedirectMiddleware',
    'myproject.middleware.AutoLanguageMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'myproject.middleware.ForceRussianMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'myproject.middleware.RefreshUserPermissionsMiddleware', 
    'django.contrib.messages.middleware.MessageMiddleware',
    # 'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'reversion.middleware.RevisionMiddleware',
]
ROOT_URLCONF = 'myproject.urls'

# ============ TEMPLATES ============

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            BASE_DIR / 'templates',  
            BASE_DIR / 'main' / 'templates',
            BASE_DIR / 'kg' / 'templates',
            BASE_DIR / 'locale',
        ],
        'APP_DIRS': True,  
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.i18n',
                'myproject.context_processors.html_lang',
                'main.context_processors.seo_meta',
                'main.context_processors.nav_menu',
            ],
        },
    },
]

WSGI_APPLICATION = 'myproject.wsgi.application'

# ============ DATABASE ============

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST', default='localhost'),
        'PORT': config('DB_PORT', default='5432'),
    }
}

# ============ ВАЛИДАЦИЯ ПАРОЛЕЙ ============

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Хеширование паролей — встроенный PBKDF2 (без внешних зависимостей).
# Безопасен по умолчанию; при росте системы можно вернуть Argon2 первым в списке.
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.ScryptPasswordHasher',
]

# ============ AUTH ============
# Глобальные LOGIN_URL/LOGIN_REDIRECT_URL/LOGOUT_REDIRECT_URL НЕ ставим:
# иначе при выходе из админки Django редиректил бы на dealer_login.
# Дилерские view (dealer_login/dealer_logout/dealer_shop) делают редиректы сами,
# а @login_required(login_url='dealer_login') передаёт URL явно.

# ============ СЕССИИ И COOKIES (БЕЗОПАСНОСТЬ) ============

# Сессия живёт 8 часов с последней активности
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_SAVE_EVERY_REQUEST = True            # обновляет expiry на каждом запросе

# JS не может прочитать cookie — защита от XSS-кражи сессии
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'              # защита от CSRF (cross-site post-запросы)

# CSRF: HttpOnly выключен (Django нужен JS-доступ для AJAX), SameSite=Lax
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'

# Защита от clickjacking — нельзя встраивать сайт в iframe
X_FRAME_OPTIONS = 'DENY'

# Не отсылать Referer при переходах на сторонние сайты
SECURE_REFERRER_POLICY = 'same-origin'

# ============ ЛОКАЛИЗАЦИЯ ============

TIME_ZONE = config('TIME_ZONE', default='Asia/Tashkent')

# ============ СТАТИЧЕСКИЕ ФАЙЛЫ ============

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'main' / 'static',
    BASE_DIR / 'kg' / 'static',   
]

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ============ БЕЗОПАСНОСТЬ ============

CSRF_TRUSTED_ORIGINS = [
    'http://127.0.0.1:8000',
    'http://localhost:8000',
    'https://faw.uz',
    'https://www.faw.uz',
    'https://faw.kg',
    'https://www.faw.kg',
]

CORS_ALLOWED_ORIGINS = [
    'https://faw.uz',
    'https://www.faw.uz',
    'https://faw.kg',
    'https://www.faw.kg',
    'http://localhost:3000',
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'http://localhost:8080',

]

CORS_ALLOW_ALL_ORIGINS = DEBUG

FRONTEND_URL = config('FRONTEND_URL', default='http://localhost:3000')

# ============ ПРОДАКШЕН НАСТРОЙКИ ============

if not DEBUG:
    CORS_ALLOW_ALL_ORIGINS = False
    CORS_ALLOWED_ORIGINS = [
        'https://faw.uz',
        'https://www.faw.uz',
        'https://faw.kg', 
        'https://www.faw.kg',
    ]
    ALLOWED_HOSTS = [
        'faw.uz',
        'www.faw.uz',
        'faw.kg', 'www.faw.kg',
        'api.faw.uz', 'api.faw.kg'
    ]
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

    # HSTS — заставляет браузер ходить только по HTTPS на год вперёд
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# ============ ЯЗЫКОВЫЕ COOKIES ============

LANGUAGE_COOKIE_NAME = 'django_language'
LANGUAGE_COOKIE_AGE = 365 * 24 * 60 * 60
LANGUAGE_COOKIE_PATH = '/'
LANGUAGE_COOKIE_SECURE = not DEBUG
LANGUAGE_COOKIE_HTTPONLY = False
LANGUAGE_COOKIE_SAMESITE = 'Lax'


LANGUAGE_COOKIE_DOMAIN = None
SESSION_COOKIE_DOMAIN = None  
CSRF_COOKIE_DOMAIN = None
# ============ CKEDITOR ============

CKEDITOR_CONFIGS = {
    'default': {
        'toolbar': 'Full',
        'toolbar_Full': [
            ['Source', '-', 'NewPage', 'Preview'],
            ['Cut', 'Copy', 'Paste', 'PasteText', 'PasteFromWord', '-', 'Undo', 'Redo'],
            ['Find', 'Replace', '-', 'SelectAll'],
            ['Image', 'Table', 'HorizontalRule', 'SpecialChar', 'Iframe'],
            '/',
            ['Bold', 'Italic', 'Underline', 'Strike', '-', 'Subscript', 'Superscript'],
            ['NumberedList', 'BulletedList', '-', 'Outdent', 'Indent', '-', 'Blockquote'],
            ['JustifyLeft', 'JustifyCenter', 'JustifyRight', 'JustifyBlock'],
            ['Link', 'Unlink', 'Anchor'],
            '/',
            ['Styles', 'Format', 'Font', 'FontSize'],
            ['TextColor', 'BGColor'],
            ['Maximize', 'ShowBlocks', 'RemoveFormat'],
        ],
        'height': 400,
        'width': '100%',
        'removePlugins': 'elementspath,exportpdf',
        'resize_enabled': True,
        'forcePasteAsPlainText': False,
        'allowedContent': True,
    },
    # Профиль для запчастей: текст + базовое форматирование, БЕЗ Image/Iframe/Table.
    'text_only': {
        'toolbar': 'TextOnly',
        'toolbar_TextOnly': [
            ['Undo', 'Redo'],
            ['Bold', 'Italic', 'Underline', 'Strike'],
            ['NumberedList', 'BulletedList', '-', 'Outdent', 'Indent', '-', 'Blockquote'],
            ['Link', 'Unlink'],
            ['RemoveFormat'],
            ['Source'],
        ],
        'height': 250,
        'width': '100%',
        # table убираем вместе с зависимыми (tabletools/tableselection/tableresize),
        # иначе CKEditor ругается 'editor-plugin-required: table requiredBy: tabletools'
        'removePlugins': 'elementspath,exportpdf,image,iframe,table,tabletools,tableselection,tableresize',
        'resize_enabled': True,
        'forcePasteAsPlainText': True,
    },
    # Профиль для вакансий: один большой блок текста вместо 4 отдельных
    # списков (обязанности/требования/условия/портрет кандидата). Format —
    # заголовки разделов через Heading 2/3 (единый размер по всему сайту,
    # не "на глаз" через FontSize), FontSize — на случай точечной правки.
    # БЕЗ Image/Iframe/Table.
    'vacancy': {
        'toolbar': 'Vacancy',
        'toolbar_Vacancy': [
            ['Undo', 'Redo'],
            ['Format', 'FontSize'],
            ['Bold', 'Italic', 'Underline'],
            ['NumberedList', 'BulletedList', '-', 'Outdent', 'Indent'],
            ['Link', 'Unlink'],
            ['RemoveFormat'],
            ['Source'],
        ],
        'format_tags': 'p;h2;h3',
        'height': 500,
        'width': '100%',
        'removePlugins': 'elementspath,exportpdf,image,iframe,table,tabletools,tableselection,tableresize',
        'resize_enabled': True,
        'forcePasteAsPlainText': True,
    },
}

CKEDITOR_UPLOAD_PATH = "uploads/"

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {funcName} {lineno} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'errors_file': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'errors.log',
            'maxBytes': 1024 * 1024 * 10,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'amocrm_file': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'amocrm.log',
            'maxBytes': 1024 * 1024 * 10,  
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'bot_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'bot.log',
            'maxBytes': 1024 * 1024 * 10,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'console': {
            'level': 'DEBUG', 
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['errors_file', 'console'],
        'level': 'WARNING',  
    },
    'loggers': {
        'django': {
            'handlers': ['errors_file'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['errors_file'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['errors_file'],
            'level': 'ERROR',
            'propagate': False,
        },
        'amocrm': {
            'handlers': ['amocrm_file'],
            'level': 'ERROR',
            'propagate': False,
        },
        'main': { 
            'handlers': ['errors_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'myproject': { 
            'handlers': ['errors_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'bot': {
            'handlers': ['bot_file', 'console'],  
            'level': 'INFO',
            'propagate': False,
        },
    },
}

os.makedirs(BASE_DIR / 'logs', exist_ok=True)

SILENCED_SYSTEM_CHECKS = ['ckeditor.W001']


# ========== amoCRM настройки ==========
AMOCRM_SUBDOMAIN = config('AMOCRM_SUBDOMAIN', default='fawtrucks')
AMOCRM_CLIENT_ID = config('AMOCRM_CLIENT_ID')
AMOCRM_CLIENT_SECRET = config('AMOCRM_CLIENT_SECRET')
AMOCRM_REDIRECT_URI = config('AMOCRM_REDIRECT_URI', default='https://faw.uz')

AMOCRM_PIPELINE_ID = config('AMOCRM_PIPELINE_ID', default='5811904', cast=int)
AMOCRM_STATUS_ID = config('AMOCRM_STATUS_ID', default='50905042', cast=int)  

# ID кастомных полей
AMOCRM_FIELD_REGION = config('AMOCRM_FIELD_REGION', default='3027829', cast=int)
AMOCRM_FIELD_PRODUCT = config('AMOCRM_FIELD_PRODUCT', default='3014844', cast=int) 
AMOCRM_FIELD_FORMNAME = config('AMOCRM_FIELD_FORMNAME', default='2194359', cast=int)
AMOCRM_FIELD_FORMID = config('AMOCRM_FIELD_FORMID', default='2194361', cast=int)
AMOCRM_FIELD_REFERER = config('AMOCRM_FIELD_REFERER', default='3022633', cast=int)
AMOCRM_FIELD_UTM = config('AMOCRM_FIELD_UTM', default='3024889', cast=int)
AMOCRM_FIELD_MESSAGE = config('AMOCRM_FIELD_MESSAGE', default='2944145', cast=int)

# UTM поля amoCRM
AMOCRM_FIELD_UTM_SOURCE   = config('AMOCRM_FIELD_UTM_SOURCE',   default='90741', cast=int)
AMOCRM_FIELD_UTM_MEDIUM   = config('AMOCRM_FIELD_UTM_MEDIUM',   default='90737', cast=int)
AMOCRM_FIELD_UTM_CAMPAIGN = config('AMOCRM_FIELD_UTM_CAMPAIGN', default='90739', cast=int)
AMOCRM_FIELD_UTM_TERM     = config('AMOCRM_FIELD_UTM_TERM',     default='90743', cast=int)
AMOCRM_FIELD_UTM_CONTENT  = config('AMOCRM_FIELD_UTM_CONTENT',  default='90735', cast=int)
AMOCRM_FIELD_UTM_REFERRER = config('AMOCRM_FIELD_UTM_REFERRER', default='90745', cast=int)

# ========== Telegram Bot настройки ==========
TELEGRAM_BOT_TOKEN = config('TELEGRAM_BOT_TOKEN', default='')
TELEGRAM_CHAT_ID = config('TELEGRAM_CHAT_ID', default='')

#ЭТИ СТРОКИ для корректной работы за nginx/reverse proxy
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True

# ========== Google reCAPTCHA v3 ==========
RECAPTCHA_ENABLED = config('RECAPTCHA_ENABLED', default=False, cast=bool)
RECAPTCHA_SITE_KEY = config('RECAPTCHA_SITE_KEY', default='')
RECAPTCHA_SECRET_KEY = config('RECAPTCHA_SECRET_KEY', default='')
RECAPTCHA_SCORE_THRESHOLD = config('RECAPTCHA_SCORE_THRESHOLD', default=0.5, cast=float)
RECAPTCHA_VERIFY_URL = 'https://www.google.com/recaptcha/api/siteverify'

