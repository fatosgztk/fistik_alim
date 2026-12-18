"""KK-25–KK-31 · Düzeltme talepleri (B-10, B-14, B-46, B-48)"""
from conftest import API, hata


def talep(s, tid, alan, yeni, neden="Yazım hatası", kim="kantarci"):
    return s.k[kim].post(f"{API}/teslimatlar/{tid}/duzeltme-talebi",
                         {"alan": alan, "yeni_deger": yeni, "neden": neden}, format="json")


def test_kk25_kantarci_tartimi_dogrudan_degistiremez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    t = hazir.get(f"/teslimatlar/{tid}")
    r = hazir.k["kantarci"].patch(f"{API}/teslimatlar/{tid}", {"brut_kg": "1500.0", "surum": t["surum"]},
                                  format="json")
    assert r.status_code in (403, 405)
    assert hazir.get(f"/teslimatlar/{tid}")["brut_kg"] == "1050.0"


def test_kk26_onaylanan_talep_uygulanir_ve_iz_birakir(hazir):
    tid = hazir.teslimat(hazir.uretici())
    r = talep(hazir, tid, "brut_kg", "1500.0")
    assert r.status_code == 201 and r.json()["durum"] == "ACIK"
    r = hazir.k["yonetici"].post(f"{API}/talepler/{r.json()['id']}/onayla", {}, format="json")
    assert r.status_code == 200
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["brut_kg"] == "1500.0" and t["net_kg"] == "1450.0"
    iz = hazir.get(f"/denetim-izi?nesne=teslimat&id={tid}")
    assert any(k["alan"] == "brut_kg" and k["eski"] == "1050.0" and k["yeni"] == "1500.0" for k in iz)


def test_kk27_reddedilen_talepte_eski_deger_kalir(hazir):
    tid = hazir.teslimat(hazir.uretici())
    tal = talep(hazir, tid, "brut_kg", "1500.0").json()
    r = hazir.k["yonetici"].post(f"{API}/talepler/{tal['id']}/reddet", {}, format="json")
    assert r.status_code == 400 and hata(r) == "NEDEN_GEREKLI"
    r = hazir.k["yonetici"].post(f"{API}/talepler/{tal['id']}/reddet", {"neden": "Tartım doğru"}, format="json")
    assert r.status_code == 200
    assert hazir.get(f"/teslimatlar/{tid}")["brut_kg"] == "1050.0"
    assert hazir.get(f"/talepler/{tal['id']}")["durum"] == "REDDEDILDI"


def test_kk28_acik_talep_varken_kabul_edilemez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    hazir.olcum(tid, "85", "2", "6")
    talep(hazir, tid, "brut_kg", "1500.0")
    r = hazir.kabul(tid)
    assert r.status_code == 409 and hata(r) == "ACIK_TALEP"


def test_kk29_ayni_anda_tek_acik_talep(hazir):
    tid = hazir.teslimat(hazir.uretici())
    assert talep(hazir, tid, "brut_kg", "1500.0").status_code == 201
    r = talep(hazir, tid, "dara_kg", "40.0")
    assert r.status_code == 409 and hata(r) == "ACIK_TALEP"


def test_kk30_yanlis_ureticiye_aktarim_tartim_anini_korur(hazir):
    a, b = hazir.uretici(), hazir.uretici()
    hazir.saat("10:15")
    tid = hazir.teslimat(a)
    anı = hazir.get(f"/teslimatlar/{tid}")["tartim_ani"]
    hazir.saat("11:00")
    hazir.fiyat_gir("kuru", "320.00", "290.00", "260.00")
    tal = talep(hazir, tid, "uretici_id", b).json()
    hazir.k["yonetici"].post(f"{API}/talepler/{tal['id']}/onayla", {}, format="json")
    hazir.olcum(tid, "85", "2", "6")
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["uretici"]["id"] == b and t["tartim_ani"] == anı
    assert t["hesap"]["birim_fiyat"] == "300.00"


def test_kk31_olcum_dogrudan_degistirilemez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    hazir.olcum(tid, "85", "2", "6")
    r = hazir.olcum(tid, "70", "2", "6")
    assert r.status_code == 409 and hata(r) == "DURUM_GECERSIZ"
    r = talep(hazir, tid, "olcum", {"citlak": "70", "kusurlu": "2", "nem": "6"}, kim="kalite")
    assert r.status_code == 201
