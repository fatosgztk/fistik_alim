"""KK-15–KK-24 · Mal kabul saatleri ve kantar tartımı (B-09, B-11, B-12, B-21, B-57)"""
from conftest import API, BUGUN, hata


def test_kk15_mesai_disinda_teslimat_acilmaz(hazir):
    uid = hazir.uretici()
    hazir.saat("18:01")
    r = hazir.teslimat_ac(uid)
    assert r.status_code == 409 and hata(r) == "MESAI_DISI"


def test_kk15b_kapanis_saati_haric_acilis_dahil(hazir):
    uid = hazir.uretici()
    hazir.saat("18:00")
    assert hata(hazir.teslimat_ac(uid)) == "MESAI_DISI"
    hazir.saat("2026-11-22T08:00:00")
    hazir.ornek_fiyatlar()
    assert hazir.teslimat_ac(uid).status_code == 201


def test_kk16_acilmis_teslimat_mesaiden_sonra_tamamlanir(hazir):
    uid = hazir.uretici()
    hazir.saat("17:59")
    tid = hazir.teslimat(uid)
    hazir.saat("18:10")
    assert hazir.olcum(tid, "85", "2", "6").status_code == 200


def test_kk17_kapali_gunde_teslimat_ve_randevu_yok(hazir):
    uid = hazir.uretici()
    assert hazir.k["kantarci"].get(f"{API}/mesai/istisna/{BUGUN}").json()["kaynak"] == "haftalik"
    r = hazir.k["yonetici"].put(f"{API}/mesai/istisna/{BUGUN}", {"kapali": True}, format="json")
    assert r.status_code == 200
    g = hazir.k["kantarci"].get(f"{API}/mesai/istisna/{BUGUN}").json()  # ekranlar da istisnayı görür
    assert g["kaynak"] == "istisna" and g["kapali"] is True
    assert hata(hazir.teslimat_ac(uid)) == "MESAI_DISI"
    r = hazir.k["kantarci"].post(f"{API}/randevular", {"uretici_id": uid, "baslangic": f"{BUGUN}T10:00:00+03:00"},
                                 format="json")
    assert r.status_code == 409 and hata(r) == "MESAI_DISI"


def test_kk18_net_agirlik_hesaplanir(hazir):
    uid = hazir.uretici()
    r = hazir.teslimat_ac(uid, brut="1050.0", dara="50.0")
    assert r.status_code == 201
    assert r.json()["durum"] == "TARTILDI" and r.json()["net_kg"] == "1000.0"


def test_kk19_dara_brute_esit_olamaz(hazir):
    r = hazir.teslimat_ac(hazir.uretici(), brut="500.0", dara="500.0")
    assert r.status_code == 400 and hata(r) == "DARA_GECERSIZ"


def test_kk20_iki_ondalik_reddedilir_yuvarlanmaz(hazir):
    r = hazir.teslimat_ac(hazir.uretici(), brut="512.45", dara="0.0")
    assert r.status_code == 400 and hata(r) == "ONDALIK_FAZLA"


def test_kk21_brut_sifir_olamaz(hazir):
    r = hazir.teslimat_ac(hazir.uretici(), brut="0", dara="0")
    assert r.status_code == 400 and hata(r) == "GECERSIZ_ALAN"


def test_kk22_turun_bir_fiyati_eksikse_acilmaz(sistem):
    y = sistem.k["yonetici"]
    for s, f in (("1", "300.00"), ("2", "270.00")):
        assert y.post(f"{API}/fiyatlar", {"tur": "kuru", "sinif": s, "fiyat": f}, format="json").status_code == 201
    r = sistem.teslimat_ac(sistem.uretici())
    assert r.status_code == 409 and hata(r) == "FIYAT_YOK"


def test_kk23_diger_turun_fiyati_gerekmez(sistem):
    sistem.fiyat_gir("kuru", "300.00", "270.00", "240.00")
    uid = sistem.uretici()
    assert hata(sistem.teslimat_ac(uid, tur="yas")) == "FIYAT_YOK"
    assert sistem.teslimat_ac(uid, tur="kuru").status_code == 201


def test_kk24_ayni_gun_iki_getiris_ayri_teslimat(hazir):
    uid = hazir.uretici()
    t1 = hazir.teslimat(uid)
    hazir.saat("14:00")
    t2 = hazir.teslimat(uid, brut="300.0", dara="10.0")
    assert t1 != t2
    assert hazir.get(f"/teslimatlar/{t2}")["net_kg"] == "290.0"
