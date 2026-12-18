"""
Ortak test altyapısı.
Testler sisteme yalnızca Arayüz Sözleşmesi'ndeki uç noktalardan erişir (kara kutu).
Saat, freezegun ile Türkiye saatine (UTC+03:00) sabitlenir.
"""
import pytest
from django.core.management import call_command
from rest_framework.test import APIClient
from freezegun import freeze_time

API = "/api/v1"
TZ = "+03:00"
BUGUN = "2026-11-21"
GUNLER = ["pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar"]


def paralel(*isler):
    """İşleri aynı anda (ayrı iş parçacıklarında) çalıştırır; her iş parçacığı kendi veritabanı
    bağlantısını sonunda kapatır."""
    import threading
    from django.db import connection
    sonuclar = [None] * len(isler)

    def calistir(i, is_):
        try:
            sonuclar[i] = is_()
        finally:
            connection.close()

    ps = [threading.Thread(target=calistir, args=(i, is_)) for i, is_ in enumerate(isler)]
    [p.start() for p in ps]
    [p.join() for p in ps]
    return sonuclar


def hata(r):
    try:
        return r.json().get("hata")
    except Exception:
        return None


def giris(ad, sifre):
    c = APIClient()
    r = c.post(f"{API}/auth/giris", {"kullanici_adi": ad, "sifre": sifre}, format="json")
    assert r.status_code == 200, r.content
    c.credentials(HTTP_AUTHORIZATION="Token " + r.json()["token"])
    return c


@pytest.fixture(autouse=True)
def test_kantari(settings):
    """Kantar portuna testlerde sabit değer döndüren test kantarı bağlanır (rastgelelik yok)."""
    from alim.kantar import TEST_KANTARI
    settings.KANTAR_ADAPTORU = "test"
    TEST_KANTARI.sifirla()
    return TEST_KANTARI


@pytest.fixture(autouse=True)
def test_cihazi(settings):
    """Analiz cihazı portuna testlerde sabit değer döndüren test cihazı bağlanır (rastgelelik yok)."""
    from alim.analiz_cihazi import TEST_CIHAZI
    settings.ANALIZ_CIHAZI_ADAPTORU = "test"
    TEST_CIHAZI.sifirla()
    return TEST_CIHAZI


@pytest.fixture(autouse=True)
def hizli_sifre(settings):
    """Testlerde şifre özetleme hızlı yapılır (yalnızca test ortamı; canlı sistem güçlü özetleme kullanır)."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def saat():
    """saat("10:55") ya da saat("2026-11-22T10:00:00") ile sistem saatini ayarlar."""
    fz = freeze_time(f"{BUGUN}T09:00:00{TZ}")
    f = fz.start()

    def ayarla(t):
        if "T" not in t:
            if t.count(":") == 1:
                t += ":00"
            t = f"{BUGUN}T{t}"
        if "+" not in t[10:]:
            t += TZ
        f.move_to(t)

    yield ayarla
    fz.stop()


class Sistem:
    def __init__(self, k, saat):
        self.k = k
        self.saat = saat
        self._tc = 10000000000

    # --- ayarlar ---
    def fiyat_gir(self, tur, f1, f2, f3):
        for sinif, f in (("1", f1), ("2", f2), ("3", f3)):
            r = self.k["yonetici"].post(f"{API}/fiyatlar", {"tur": tur, "sinif": sinif, "fiyat": f}, format="json")
            assert r.status_code == 201, r.content

    def ornek_fiyatlar(self):
        self.fiyat_gir("kuru", "300.00", "270.00", "240.00")
        self.fiyat_gir("yas", "150.00", "135.00", "120.00")

    def ornek_esikler(self):
        esik = {
            "kuru": {"1": ["80", "3", "7"], "2": ["60", "6", "9"], "3": ["40", "10", "12"]},
            "yas": {"1": ["80", "3", "40"], "2": ["60", "6", "45"], "3": ["40", "10", "50"]},
        }
        govde = {tur: {s: {"citlak_en_az": v[0], "kusurlu_en_fazla": v[1], "nem_en_fazla": v[2]}
                       for s, v in d.items()} for tur, d in esik.items()}
        r = self.k["yonetici"].put(f"{API}/kalite-esikleri", govde, format="json")
        assert r.status_code == 200, r.content

    def ornek_kesintiler(self):
        ids = {}
        for ad, tip, deger in (("Stopaj", "oran", "2"), ("Borsa tescil", "oran", "0.2"), ("Çuval", "sabit", "50.00")):
            r = self.k["yonetici"].post(f"{API}/kesintiler", {"ad": ad, "tip": tip, "deger": deger}, format="json")
            assert r.status_code == 201, r.content
            ids[ad] = r.json()["id"]
        return ids

    # --- üretici ---
    def uretici(self, tc=None, iban=None):
        self._tc += 1
        tc = tc or str(self._tc)
        r = self.k["kantarci"].post(f"{API}/ureticiler", {
            "ad_soyad": "Üretici " + tc[-3:], "tc_kimlik_no": tc,
            "telefon": "05320000000", "kvkk_aydinlatma": True}, format="json")
        assert r.status_code == 201, r.content
        uid = r.json()["id"]
        if iban:
            r = self.k["muhasebe"].put(f"{API}/ureticiler/{uid}/iban", {"iban": iban}, format="json")
            assert r.status_code == 200, r.content
        return uid

    # --- teslimat akışı ---
    def teslimat_ac(self, uid, tur="kuru", brut="1050.0", dara="50.0", kim="kantarci"):
        return self.k[kim].post(f"{API}/teslimatlar", {
            "uretici_id": uid, "tur": tur, "brut_kg": brut, "dara_kg": dara,
            "getiren_kendisi": True}, format="json")

    def teslimat(self, uid, tur="kuru", brut="1050.0", dara="50.0"):
        r = self.teslimat_ac(uid, tur, brut, dara)
        assert r.status_code == 201, r.content
        return r.json()["id"]

    def olcum(self, tid, citlak, kusurlu, nem):
        return self.k["kalite"].post(f"{API}/teslimatlar/{tid}/olcum",
                                     {"citlak": citlak, "kusurlu": kusurlu, "nem": nem}, format="json")

    def kabul(self, tid, kim="kantarci"):
        return self.k[kim].post(f"{API}/teslimatlar/{tid}/kabul", {}, format="json")

    def kabul_edilmis(self, uid, tur="kuru", brut="1050.0", dara="50.0", olcum=("85", "2", "6")):
        tid = self.teslimat(uid, tur, brut, dara)
        assert self.olcum(tid, *olcum).status_code == 200
        r = self.kabul(tid)
        assert r.status_code == 200, r.content
        return tid

    def get(self, yol, kim="yonetici"):
        r = self.k[kim].get(f"{API}{yol}")
        assert r.status_code == 200, r.content
        return r.json()


@pytest.fixture
def kurulum(db):
    # Eşzamanlılık testleri @pytest.mark.django_db(transaction=True) ile gerçek işlemlerle çalışır.
    call_command("kurulum", kullanici_adi="yonetici", sifre="Yonetici-123")


@pytest.fixture
def sistem(kurulum, saat):
    y = giris("yonetici", "Yonetici-123")
    k = {"yonetici": y}
    for ad, rol in (("kantarci", "kantarci"), ("kantarci2", "kantarci"), ("kalite", "kalite_kontrolcu"),
                    ("muhasebe", "muhasebe"), ("muhasebe2", "muhasebe")):
        r = y.post(f"{API}/kullanicilar", {"kullanici_adi": ad, "sifre": ad + "-Sifre1", "rol": rol}, format="json")
        assert r.status_code == 201, r.content
        k[ad] = giris(ad, ad + "-Sifre1")
    r = y.put(f"{API}/mesai/haftalik", {g: {"acilis": "08:00", "kapanis": "18:00"} for g in GUNLER}, format="json")
    assert r.status_code == 200, r.content
    r = y.put(f"{API}/randevu-ayari", {"dilim_kapasitesi": 2}, format="json")
    assert r.status_code == 200, r.content
    # KK-01–KK-88 elle giriş kipinde yazıldı; kantar simülatörü testleri test_10_kantar.py'dedir.
    r = y.put(f"{API}/tartim-ayari", {"kaynak": "elle"}, format="json")
    assert r.status_code == 200, r.content
    # Ölçümler de aynı şekilde elle giriş kipinde; analiz cihazı testleri test_11_analiz_cihazi.py'dedir.
    r = y.put(f"{API}/olcum-ayari", {"kaynak": "elle"}, format="json")
    assert r.status_code == 200, r.content
    s = Sistem(k, saat)
    s.ornek_esikler()
    return s


@pytest.fixture
def hazir(sistem):
    """Fiyatlar ve kesintiler girilmiş, saat 09:00 olan sistem."""
    sistem.ornek_fiyatlar()
    sistem.ornek_kesintiler()
    return sistem
