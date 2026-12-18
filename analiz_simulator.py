"""Analiz cihazı simülatörü (B-14). Kalite kontrolcünün numune analiz cihazı (çıtlak/kusurlu sayımı ve
nem ölçer) gibi ayrı çalışan küçük bir programdır. Django ona analiz cihazı portu üzerinden bağlanır.
Kantar simülatörüyle (kantar_simulator.py) aynı yapıdadır.

Çalıştırma:   python analiz_simulator.py              (port 8101, rastgele gerçekçi değerler)
              python analiz_simulator.py --sabit-citlak 85 --sabit-kusurlu 2 --sabit-nem 6   (her zaman aynı değer)

Uç noktalar:  POST /basla {"numune": 12, "tur": "kuru" | "yas"}  → 12 numaralı teslimatın numunesi analiz edilir
              GET  /anlik → {"citlak": "84.6", "kusurlu": "2.1", "nem": "6.3", "hazir": false, "numune": 12}
                            (nem ölçer birkaç saniye oynar, sonra sonuç hazır olur)
Gerçek cihaz gibi aynı anda tek numune analiz eder: yeni /basla önceki analizin yerini alır.
"""
import argparse
import json
import random
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALANLAR = ("citlak", "kusurlu", "nem")
# Gerçekçi aralıklar: yaş fıstık kabuğu ve meyvesi nemli olduğu için nem çok daha yüksektir.
ARALIK = {"kuru": {"citlak": (45, 95), "kusurlu": (0.5, 11), "nem": (4, 11)},
          "yas": {"citlak": (45, 95), "kusurlu": (0.5, 11), "nem": (35, 52)}}


class Simulator:
    def __init__(self, sabit=None, sure=3.0, rastgele=None):
        self.sabit = sabit or {}          # ör. {"citlak": "85"}: denemelerde rastgelelik olmasın diye
        self.sure = sure                  # ölçümün sürdüğü süre (saniye)
        self.r = rastgele or random.Random()
        self.hedef = {a: Decimal("0.0") for a in ALANLAR}
        self.baslangic, self.numune = None, None

    def basla(self, numune, tur, simdi):
        if tur not in ARALIK:
            raise ValueError("tur kuru ya da yas olmalıdır")
        if not isinstance(numune, int) or isinstance(numune, bool):
            raise ValueError("numune teslimat numarası olmalıdır")
        for a in ALANLAR:
            if a in self.sabit:
                self.hedef[a] = Decimal(str(self.sabit[a]))
            else:
                alt, ust = ARALIK[tur][a]
                self.hedef[a] = Decimal(str(round(self.r.uniform(alt, ust), 1)))
        self.numune, self.baslangic = numune, simdi

    def anlik(self, simdi):
        if self.baslangic is None:
            return {a: Decimal("0.0") for a in ALANLAR}, False
        gecen = simdi - self.baslangic
        if gecen >= self.sure:
            return dict(self.hedef), True
        out = {}
        for a in ALANLAR:
            oynama = max(float(self.hedef[a]) * .08, .5) * (1 - gecen / self.sure) * self.r.uniform(-1, 1)
            out[a] = Decimal(str(round(min(max(float(self.hedef[a]) + oynama, 0), 100), 1)))
        return out, False


def sunucu(sim, port):
    class Isleyici(BaseHTTPRequestHandler):
        def _cevap(self, kod, veri):
            govde = json.dumps(veri).encode()
            self.send_response(kod)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)

        def do_GET(self):
            if self.path != "/anlik":
                return self._cevap(404, {"hata": "BULUNAMADI"})
            d, hazir = sim.anlik(time.monotonic())
            self._cevap(200, {**{a: f"{d[a]:.1f}" for a in ALANLAR}, "hazir": hazir, "numune": sim.numune})

        def do_POST(self):
            if self.path != "/basla":
                return self._cevap(404, {"hata": "BULUNAMADI"})
            try:
                veri = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                sim.basla(veri.get("numune"), veri.get("tur"), time.monotonic())
            except (ValueError, json.JSONDecodeError) as e:
                return self._cevap(400, {"hata": "GECERSIZ_ALAN", "mesaj": str(e)})
            self._cevap(200, {"durum": "analiz_basladi"})

        def log_message(self, *a):
            pass

    print(f"Analiz cihazı simülatörü çalışıyor: http://127.0.0.1:{port}  (durdurmak için Ctrl+C)")
    ThreadingHTTPServer(("127.0.0.1", port), Isleyici).serve_forever()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Analiz cihazı simülatörü")
    p.add_argument("--port", type=int, default=8101)
    p.add_argument("--sabit-citlak")
    p.add_argument("--sabit-kusurlu")
    p.add_argument("--sabit-nem")
    p.add_argument("--sure", type=float, default=3.0)
    a = p.parse_args()
    sabit = {k: v for k, v in (("citlak", a.sabit_citlak), ("kusurlu", a.sabit_kusurlu), ("nem", a.sabit_nem)) if v}
    sunucu(Simulator(sabit=sabit, sure=a.sure), a.port)
