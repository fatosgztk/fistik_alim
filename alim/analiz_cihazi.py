"""Analiz cihazı portu (B-14). Sistem çıtlak, kusurlu ve nem ölçümünü her zaman buradan alır.
Kantar portuyla (B-10) aynı mantık: porta ayrı çalışan analiz cihazı simülatörü (HTTP) ya da testlerde
sabit değer döndüren test cihazı bağlanır. Elle giriş, ayar 'elle' olduğunda ya da cihaza bağlanılamadığında
yedek olarak kullanılır."""
import json
import urllib.request
from decimal import Decimal

from django.conf import settings

ALANLAR = ("citlak", "kusurlu", "nem")


class CihazYok(Exception):
    pass


class HttpCihaz:
    def __init__(self):
        self.adres = getattr(settings, "ANALIZ_CIHAZI_ADRESI", "http://127.0.0.1:8101")

    def _istek(self, yol, govde=None):
        try:
            veri = json.dumps(govde).encode() if govde is not None else None
            istek = urllib.request.Request(self.adres + yol, data=veri, method="POST" if veri else "GET",
                                           headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(istek, timeout=2) as r:
                return json.loads(r.read())
        except Exception as e:
            raise CihazYok(str(e))

    def basla(self, numune, tur):
        self._istek("/basla", {"numune": numune, "tur": tur})

    def anlik(self):
        """({citlak, kusurlu, nem} Decimal, sonuç hazır mı, şu an analiz edilen numune (teslimat no) ya da None)."""
        d = self._istek("/anlik")
        return {a: Decimal(str(d[a])) for a in ALANLAR}, bool(d["hazir"]), d.get("numune")

    def erisilebilir(self):
        try:
            self.anlik()
            return True
        except CihazYok:
            return False


class TestCihazi:
    """Testlerde rastgelelik olmasın diye her zaman verilen sabit değeri döndürür."""

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        self.degerler = {"citlak": Decimal("85.0"), "kusurlu": Decimal("2.0"), "nem": Decimal("6.0")}
        self.hazir, self.acik, self.numune = True, True, None

    def basla(self, numune, tur):
        if not self.acik:
            raise CihazYok("cihaz kapalı")
        self.numune = numune

    def anlik(self):
        if not self.acik:
            raise CihazYok("cihaz kapalı")
        return dict(self.degerler), self.hazir, self.numune

    def erisilebilir(self):
        return self.acik


TEST_CIHAZI = TestCihazi()


def port():
    return TEST_CIHAZI if getattr(settings, "ANALIZ_CIHAZI_ADAPTORU", "http") == "test" else HttpCihaz()
