"""KK-01–KK-05 · Kullanıcılar, roller ve kişisel veri (B-02, B-43)"""
from conftest import API, hata, giris


def test_kk01_kurulumda_tek_yonetici(kurulum):
    y = giris("yonetici", "Yonetici-123")
    r = y.get(f"{API}/kullanicilar")
    assert r.status_code == 200
    liste = r.json()
    assert len(liste) == 1 and liste[0]["rol"] == "yonetici"


def test_kk02_kantarci_hesap_acamaz(sistem):
    r = sistem.k["kantarci"].post(f"{API}/kullanicilar",
                                  {"kullanici_adi": "yeni", "sifre": "Yeni-Sifre1", "rol": "kantarci"}, format="json")
    assert r.status_code == 403 and hata(r) == "YETKI_YOK"


def test_kk03_kullanicinin_tek_rolu_olur(sistem):
    y = sistem.k["yonetici"]
    ayse = y.post(f"{API}/kullanicilar", {"kullanici_adi": "ayse", "sifre": "Ayse-Sifre1", "rol": "kantarci"},
                  format="json").json()
    r = y.patch(f"{API}/kullanicilar/{ayse['id']}", {"rol": ["kantarci", "muhasebe"], "surum": ayse["surum"]},
                format="json")
    assert r.status_code == 400 and hata(r) == "GECERSIZ_ALAN"
    assert y.get(f"{API}/kullanicilar/{ayse['id']}").json()["rol"] == "kantarci"


def test_kk04_kalite_kontrolcu_tc_ve_iban_gormez(hazir):
    uid = hazir.uretici(iban="TR000000000000000000000001")
    tid = hazir.teslimat(uid)
    t = hazir.get(f"/teslimatlar/{tid}", kim="kalite")
    assert "ad_soyad" in t["uretici"]
    assert "tc_kimlik_no" not in t["uretici"] and "iban" not in t["uretici"]


def test_kk05_kantarci_tc_gorur_iban_gormez(hazir):
    uid = hazir.uretici(iban="TR000000000000000000000001")
    u = hazir.get(f"/ureticiler/{uid}", kim="kantarci")
    assert "tc_kimlik_no" in u and "iban" not in u
    m = hazir.get(f"/ureticiler/{uid}", kim="muhasebe")
    assert m["iban"] == "TR000000000000000000000001"
