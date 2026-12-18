"""Kantar simülatörü (B-10). Gerçek bir kantar gibi ayrı çalışan küçük bir programdır.
Django ona kantar portu üzerinden bağlanır ve ağırlığı okur.

Çalıştırma:   python kantar_simulator.py              (port 8100, rastgele gerçekçi ağırlık)
              python kantar_simulator.py --sabit-brut 1050.0 --sabit-dara 50.0   (her zaman aynı değer)

Uç noktalar:  POST /basla {"olcum": "brut" | "dara"}  → yeni tartım başlar
              GET  /anlik → {"deger": "1043.7", "sabit": false, "olcum": "brut"}
                            (birkaç saniye oynar, sonra sabitlenir; "olcum" şu an hangi tartımın yapıldığını söyler)
Gerçek kantar gibi aynı anda tek tartım yapar: yeni /basla önceki tartımın yerini alır.
"""
import argparse
import json
import random
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Simulator:
    def __init__(self, sabit=None, sure=3.0, rastgele=None):
        self.sabit = sabit or {}          # ör. {"brut": "1050.0"}: testlerde rastgelelik olmasın diye
        self.sure = sure                  # değerin oynadığı süre (saniye)
        self.r = rastgele or random.Random()
        self.hedef, self.baslangic, self.son_brut = Decimal("0.0"), None, None
        self.olcum = None                 # şu an yapılan tartım: "brut", "dara" ya da None (KK-97)

    def basla(self, olcum, simdi):
        if olcum not in ("brut", "dara"):
            raise ValueError("olcum brut ya da dara olmalıdır")
        if olcum in self.sabit:
            self.hedef = Decimal(str(self.sabit[olcum]))
        elif olcum == "brut":
            self.hedef = Decimal(str(round(self.r.uniform(150, 2000), 1)))
        else:  # dara: son brütün %3–12'si (çuval/araç darası gibi)
            taban = float(self.son_brut or 1000)
            self.hedef = Decimal(str(round(taban * self.r.uniform(.03, .12), 1)))
        if olcum == "brut":
            self.son_brut = self.hedef
        self.olcum = olcum
        self.baslangic = simdi

    def anlik(self, simdi):
        if self.baslangic is None:
            return Decimal("0.0"), True
        gecen = simdi - self.baslangic
        if gecen >= self.sure:
            return self.hedef, True
        oynama = float(self.hedef) * .04 * (1 - gecen / self.sure) * self.r.uniform(-1, 1)
        return Decimal(str(round(max(float(self.hedef) + oynama, 0), 1))), False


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
            d, s = sim.anlik(time.monotonic())
            self._cevap(200, {"deger": f"{d:.1f}", "sabit": s, "olcum": sim.olcum})

        def do_POST(self):
            if self.path != "/basla":
                return self._cevap(404, {"hata": "BULUNAMADI"})
            try:
                veri = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                sim.basla(veri.get("olcum"), time.monotonic())
            except (ValueError, json.JSONDecodeError) as e:
                return self._cevap(400, {"hata": "GECERSIZ_ALAN", "mesaj": str(e)})
            self._cevap(200, {"durum": "tartim_basladi"})

        def log_message(self, *a):
            pass

    print(f"Kantar simülatörü çalışıyor: http://127.0.0.1:{port}  (durdurmak için Ctrl+C)")
    ThreadingHTTPServer(("127.0.0.1", port), Isleyici).serve_forever()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Kantar simülatörü")
    p.add_argument("--port", type=int, default=8100)
    p.add_argument("--sabit-brut")
    p.add_argument("--sabit-dara")
    p.add_argument("--sure", type=float, default=3.0)
    a = p.parse_args()
    sabit = {k: v for k, v in (("brut", a.sabit_brut), ("dara", a.sabit_dara)) if v}
    sunucu(Simulator(sabit=sabit, sure=a.sure), a.port)
