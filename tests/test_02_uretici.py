"""KK-06–KK-14 · Üretici kaydı (B-05–B-08)"""
from conftest import API, hata


def yeni(sistem, **degis):
    govde = {"ad_soyad": "Ahmet Kaya", "tc_kimlik_no": "12345678901", "telefon": "05321234567",
             "kvkk_aydinlatma": True}
    govde.update(degis)
    govde = {a: b for a, b in govde.items() if b is not None}
    return sistem.k["kantarci"].post(f"{API}/ureticiler", govde, format="json")


def test_kk06_zorunlu_alan_eksik(sistem):
    r = yeni(sistem, telefon=None)
    assert r.status_code == 400 and hata(r) == "ZORUNLU_ALAN"


def test_kk07_ayni_tc_ikinci_kayit_reddedilir(sistem):
    assert yeni(sistem).status_code == 201
    r = yeni(sistem, ad_soyad="Başka Biri")
    assert r.status_code == 409 and hata(r) == "TC_KAYITLI"


def test_kk08_kvkk_kutusu_isaretsiz(sistem):
    r = yeni(sistem, kvkk_aydinlatma=False)
    assert r.status_code == 400 and hata(r) == "KVKK_ONAYI_YOK"


def test_kk09_kayitsiz_kisiye_teslimat_acilmaz(hazir):
    r = hazir.teslimat_ac(999999)
    assert r.status_code == 404 and hata(r) == "URETICI_YOK"


def test_kk10_kantarci_iban_giremez(sistem):
    uid = sistem.uretici()
    r = sistem.k["kantarci"].put(f"{API}/ureticiler/{uid}/iban", {"iban": "TR000000000000000000000001"},
                                 format="json")
    assert r.status_code == 403 and hata(r) == "YETKI_YOK"


def test_kk11_iban_degisikligi_denetim_izine_yazilir(sistem):
    uid = sistem.uretici(iban="TR000000000000000000000001")
    r = sistem.k["muhasebe"].put(f"{API}/ureticiler/{uid}/iban", {"iban": "TR000000000000000000000002"},
                                 format="json")
    assert r.status_code == 200
    iz = sistem.get(f"/denetim-izi?nesne=uretici&id={uid}")
    kayit = [k for k in iz if k["alan"] == "iban"][-1]
    assert kayit["eski"] == "TR000000000000000000000001"
    assert kayit["yeni"] == "TR000000000000000000000002"
    assert kayit["kullanici"] == "muhasebe" and kayit["zaman"]


def test_kk12_acik_teslimati_olan_pasiflestirilemez(hazir):
    uid = hazir.uretici()
    tid = hazir.teslimat(uid)
    assert hazir.olcum(tid, "85", "2", "6").status_code == 200
    r = hazir.k["yonetici"].post(f"{API}/ureticiler/{uid}/pasiflestir", {}, format="json")
    assert r.status_code == 409 and hata(r) == "ACIK_TESLIMAT_VAR"


def test_kk13_pasif_ureticiye_teslimat_acilmaz(hazir):
    uid = hazir.uretici()
    assert hazir.k["yonetici"].post(f"{API}/ureticiler/{uid}/pasiflestir", {}, format="json").status_code == 200
    r = hazir.teslimat_ac(uid)
    assert r.status_code == 409 and hata(r) == "URETICI_PASIF"


def test_kk14_baskasi_getirdiyse_ad_zorunlu(hazir):
    uid = hazir.uretici()
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar", {"uretici_id": uid, "tur": "kuru", "brut_kg": "1050.0",
                                                        "dara_kg": "50.0", "getiren_kendisi": False}, format="json")
    assert r.status_code == 400 and hata(r) == "ZORUNLU_ALAN"
