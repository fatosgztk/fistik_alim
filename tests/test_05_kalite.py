"""KK-32–KK-41 · Kalite sınıflandırması (B-14–B-18) · Örnek eşikler Ek-A"""
from conftest import API, hata


def sinifla(s, olc, tur="kuru"):
    tid = s.teslimat(s.uretici(), tur=tur)
    r = s.olcum(tid, *olc)
    return tid, r


def test_kk32_birinci_sinif(hazir):
    tid, r = sinifla(hazir, ("85", "2", "6"))
    assert r.status_code == 200
    assert r.json()["durum"] == "SINIFLANDIRILDI" and r.json()["sinif"] == "1"


def test_kk33_tam_esik_ust_sinifa_girer(hazir):
    _, r = sinifla(hazir, ("80", "3", "7"))
    assert r.json()["sinif"] == "1"


def test_kk34_bir_olcum_sinifi_dusurur(hazir):
    _, r = sinifla(hazir, ("90", "2", "10"))
    assert r.json()["sinif"] == "3"


def test_kk35_hicbir_sinifi_saglamayan_iskarta(hazir):
    tid, r = sinifla(hazir, ("50", "15", "6"))
    assert r.json()["sinif"] == "ISKARTA"


def test_kk36_olcum_0_100_disinda_olamaz(hazir):
    _, r = sinifla(hazir, ("105", "2", "6"))
    assert r.status_code == 400 and hata(r) == "GECERSIZ_ALAN"


def test_kk37_itiraz_ikinci_olcum_gecerli(hazir):
    tid, _ = sinifla(hazir, ("70", "2", "6"))
    assert hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/itiraz", {}, format="json").status_code == 200
    r = hazir.kabul(tid)
    assert r.status_code == 409 and hata(r) == "ITIRAZ_ACIK"
    r = hazir.olcum(tid, "85", "2", "6")
    assert r.status_code == 200 and r.json()["sinif"] == "1"
    olc = hazir.get(f"/teslimatlar/{tid}")["olcumler"]
    assert len(olc) == 2 and olc[0]["gecerli"] is False and olc[1]["gecerli"] is True


def test_kk38_itiraz_bir_kez(hazir):
    tid, _ = sinifla(hazir, ("70", "2", "6"))
    hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/itiraz", {}, format="json")
    hazir.olcum(tid, "72", "2", "6")
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/itiraz", {}, format="json")
    assert r.status_code == 409 and hata(r) == "ITIRAZ_YAPILDI"


def test_kk39_iskarta_kabul_edilemez(hazir):
    tid, _ = sinifla(hazir, ("50", "15", "6"))
    r = hazir.kabul(tid)
    assert r.status_code == 409 and hata(r) == "ISKARTA_KABUL_EDILEMEZ"


def test_kk40_ikinci_iskartada_otomatik_iptal(hazir):
    tid, _ = sinifla(hazir, ("50", "15", "6"))
    hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/itiraz", {}, format="json")
    hazir.olcum(tid, "45", "12", "6")
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["durum"] == "IPTAL" and t["iptal_nedeni"] == "ıskarta"
    stok = hazir.get("/stok")
    assert all(v == "0.0" for tur in stok.values() for v in tur.values())


def test_kk41_nem_agirliktan_dusulmez(hazir):
    tid, r = sinifla(hazir, ("70", "5", "9"))
    assert r.json()["sinif"] == "2"
    h = hazir.get(f"/teslimatlar/{tid}")["hesap"]
    assert h["teslimat_tutari"] == "270000.00"
