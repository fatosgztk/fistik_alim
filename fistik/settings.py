import mimetypes
from pathlib import Path

# Windows'ta kayıt defteri .css ve .js dosyalarını bazen "text/plain" olarak tanıtır;
# tarayıcı da bu yüzden stil ve betikleri yüklemez (sayfa boş görünür). Doğru türleri zorla.
mimetypes.add_type("text/css", ".css", True)
mimetypes.add_type("text/javascript", ".js", True)

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = "gelistirme-anahtari-canliya-cikmadan-degistirin"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "alim",
]

MIDDLEWARE = [
    "alim.middleware.SilmeYokMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "fistik.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "fistik.wsgi.application"

# Her istek tek bir veritabanı işlemidir (transaction). SQLite'ta IMMEDIATE kip,
# aynı anda gelen yazma isteklerini sıraya koyar; böylece çift ödeme ya da
# aynı borcun iki kez düşülmesi gibi durumlar oluşamaz (B-48).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "ATOMIC_REQUESTS": True,
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 30},
        "TEST": {"NAME": str(BASE_DIR / "test_db.sqlite3")},
    }
}

# Kantar portu (B-10): "http" ayrı çalışan kantar simülatörüne bağlanır; testler "test" kullanır.
KANTAR_ADAPTORU = "http"
KANTAR_ADRESI = "http://127.0.0.1:8100"

# Analiz cihazı portu (B-14): "http" ayrı çalışan analiz cihazı simülatörüne bağlanır; testler "test" kullanır.
ANALIZ_CIHAZI_ADAPTORU = "http"
ANALIZ_CIHAZI_ADRESI = "http://127.0.0.1:8101"

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
        "alim.yetki.SifreKontrol",
    ],
    "EXCEPTION_HANDLER": "alim.hata.hata_isleyici",
    "UNAUTHENTICATED_USER": None,
}
