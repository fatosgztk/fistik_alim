"""Kantar portu (B-10). Sistem ağırlığı her zaman buradan alır.
Porta bağlanabilenler: ayrı çalışan kantar simülatörü (HTTP) ve testlerde sabit değer döndüren test kantarı.
Elle giriş, ayar 'elle' olduğunda ya da kantara bağlanılamadığında yedek olarak kullanılır."""
import json
import urllib.request
from decimal import Decimal

from django.conf import settings


class KantarYok(Exception):
    pass


class HttpKantar:
    def __init__(self):
        self.adres = getattr(settings, "KANTAR_ADRESI", "http://127.0.0.1:8100")

    def _istek(self, yol, govde=None):
        try:
            veri = json.dumps(govde).encode() if govde is not None else None
            istek = urllib.request.Request(self.adres + yol, data=veri, method="POST" if veri else "GET",
                                           headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(istek, timeout=2) as r:
                return json.loads(r.read())
        except Exception as e:
            raise KantarYok(str(e))

    def basla(self, olcum):
        self._istek("/basla", {"olcum": olcum})

    def anlik(self):
        """(değer, sabit mi, şu an tartılan: "brut" | "dara" | None) döndürür."""
        d = self._istek("/anlik")
        return Decimal(str(d["deger"])), bool(d["sabit"]), d.get("olcum")

    def erisilebilir(self):
        try:
            self.anlik()
            return True
        except KantarYok:
            return False


class TestKantari:
    """Testlerde rastgelelik olmasın diye her zaman verilen sabit değeri döndürür."""

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        self.degerler = {"brut": Decimal("1050.0"), "dara": Decimal("50.0")}
        self.sabit, self.acik, self.olcum = True, True, "brut"

    def basla(self, olcum):
        if not self.acik:
            raise KantarYok("kantar kapalı")
        self.olcum = olcum

    def anlik(self):
        if not self.acik:
            raise KantarYok("kantar kapalı")
        return self.degerler[self.olcum], self.sabit, self.olcum

    def erisilebilir(self):
        return self.acik


TEST_KANTARI = TestKantari()


def port():
    return TEST_KANTARI if getattr(settings, "KANTAR_ADAPTORU", "http") == "test" else HttpKantar()
