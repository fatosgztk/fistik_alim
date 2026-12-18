"""KK-42–KK-50 · Kabul, iptal, stok girişi ve günlük fiyat (B-13, B-19–B-23, B-34)"""
from conftest import API, hata


def test_kk42_kabulde_stok_artar(hazir):
    uid = hazir.uretici()
    hazir.kabul_edilmis(uid, brut="2050.0", dara="50.0")
    tid = hazir.teslimat(uid)
    hazir.olcum(tid, "85", "2", "6")
    assert hazir.get("/stok")["kuru"]["1"] == "2000.0"
    r = hazir.kabul(tid)
    assert r.status_code == 200 and r.json()["durum"] == "KABUL_EDILDI"
    assert hazir.get("/stok")["kuru"]["1"] == "3000.0"


def test_kk43_kabulden_sonra_iptal_yok(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/iptal", {"neden": "Vazgeçti"}, format="json")
    assert r.status_code == 409 and hata(r) == "DURUM_GECERSIZ"


def test_kk44_iptal_nedeni_zorunlu_kayit_silinmez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    hazir.olcum(tid, "85", "2", "6")
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/iptal", {}, format="json")
    assert r.status_code == 400 and hata(r) == "NEDEN_GEREKLI"
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/iptal", {"neden": "Fiyatı beğenmedi"}, format="json")
    assert r.status_code == 200
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["durum"] == "IPTAL" and t["iptal_nedeni"] == "Fiyatı beğenmedi"


def test_kk45_siniflandirilmamis_kabul_edilemez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    r = hazir.kabul(tid)
    assert r.status_code == 409 and hata(r) == "DURUM_GECERSIZ"


def test_kk46_tartim_anindaki_fiyat(hazir):
    uid = hazir.uretici()
    hazir.saat("10:55")
    tid = hazir.teslimat(uid)
    hazir.saat("11:00")
    assert hazir.k["yonetici"].post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "1", "fiyat": "320.00"},
                                    format="json").status_code == 201
    hazir.saat("11:30")
    hazir.olcum(tid, "85", "2", "6")
    assert hazir.get(f"/teslimatlar/{tid}")["hesap"]["birim_fiyat"] == "300.00"


def test_kk47_ayni_saniyedeki_fiyat_gecerli(hazir):
    uid = hazir.uretici()
    hazir.saat("11:00:00")
    hazir.k["yonetici"].post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "1", "fiyat": "320.00"}, format="json")
    tid = hazir.teslimat(uid)
    hazir.olcum(tid, "85", "2", "6")
    assert hazir.get(f"/teslimatlar/{tid}")["hesap"]["birim_fiyat"] == "320.00"


def test_kk48_ust_sinif_alt_siniftan_ucuz_olamaz(sistem):
    y = sistem.k["yonetici"]
    y.post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "1", "fiyat": "270.00"}, format="json")
    r = y.post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "2", "fiyat": "300.00"}, format="json")
    assert r.status_code == 400 and hata(r) == "FIYAT_SIRASI"
    r = y.post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "2", "fiyat": "270.00"}, format="json")
    assert r.status_code == 201


def test_kk49_ileri_tarihli_fiyat_girilemez(sistem):
    r = sistem.k["yonetici"].post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "1", "fiyat": "300.00",
                                                      "gecerlilik": "2026-11-22T08:00:00+03:00"}, format="json")
    assert r.status_code == 400 and hata(r) == "ILERI_TARIH"


def test_kk50_fiyat_duzeltmesi_kabul_edilmisi_etkilemez(sistem):
    y = sistem.k["yonetici"]
    f1 = y.post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": "1", "fiyat": "3000.00"}, format="json").json()
    sistem.fiyat_gir("kuru", "3000.00", "270.00", "240.00")
    uid = sistem.uretici()
    b = sistem.kabul_edilmis(uid)
    a = sistem.teslimat(uid)
    sistem.olcum(a, "85", "2", "6")
    r = y.post(f"{API}/fiyatlar/{f1['id']}/duzelt", {"fiyat": "300.00"}, format="json")
    assert r.status_code == 400 and hata(r) == "NEDEN_GEREKLI"
    son = y.get(f"{API}/fiyatlar/bugun").json()["kuru"]["1"]
    r = y.post(f"{API}/fiyatlar/{son['id']}/duzelt", {"fiyat": "300.00", "neden": "Yazım hatası"}, format="json")
    assert r.status_code == 200
    assert sistem.get(f"/teslimatlar/{a}")["hesap"]["teslimat_tutari"] == "300000.00"
    assert sistem.get(f"/teslimatlar/{b}")["hesap"]["teslimat_tutari"] == "3000000.00"
