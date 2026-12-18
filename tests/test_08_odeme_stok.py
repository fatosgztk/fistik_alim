"""KK-59–KK-67 · Ödeme ve depo stoku (B-29–B-35, B-47, B-48)"""
import pytest
from conftest import API, hata, paralel


def ode(s, tids, yontem="nakit", kim="muhasebe", **ek):
    govde = {"teslimat_idleri": tids, "yontem": yontem}
    govde.update(ek)
    return s.k[kim].post(f"{API}/odemeler", govde, format="json")


def test_kk59_kabul_edilmemis_odenemez(hazir):
    tid = hazir.teslimat(hazir.uretici())
    hazir.olcum(tid, "85", "2", "6")
    r = ode(hazir, [tid])
    assert r.status_code == 409 and hata(r) == "DURUM_GECERSIZ"


def test_kk60_ibansiz_havale_reddedilir_nakit_kabul(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    r = ode(hazir, [tid], "havale")
    assert r.status_code == 409 and hata(r) == "IBAN_YOK"
    r = ode(hazir, [tid], "nakit")
    assert r.status_code == 201 and r.json()["tutar"] == "293350.00"
    assert hazir.get(f"/teslimatlar/{tid}")["durum"] == "ODENDI"


def test_kk61_tek_odemede_ayni_ureticinin_teslimatlari(hazir):
    a, b = hazir.uretici(), hazir.uretici()
    a1, a2 = hazir.kabul_edilmis(a), hazir.kabul_edilmis(a)
    b1 = hazir.kabul_edilmis(b)
    r = ode(hazir, [a1, a2])
    assert r.status_code == 201 and r.json()["tutar"] == "586700.00"
    a3 = hazir.kabul_edilmis(a)
    r = ode(hazir, [a3, b1])
    assert r.status_code == 400 and hata(r) == "FARKLI_URETICI"


@pytest.mark.eszamanli
@pytest.mark.django_db(transaction=True)
def test_kk62_eszamanli_cift_odeme_engellenir(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    sonuc = paralel(lambda: ode(hazir, [tid], kim="muhasebe"), lambda: ode(hazir, [tid], kim="muhasebe2"))
    kodlar = sorted(r.status_code for r in sonuc)
    assert kodlar == [201, 409]
    assert [hata(r) for r in sonuc if r.status_code == 409] == ["ZATEN_ODENDI"]


def test_kk63_tutar_degistirilemez(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    r = ode(hazir, [tid], tutar="290000.00")
    assert r.status_code == 400 and hata(r) == "TUTAR_UYUSMUYOR"


def test_kk64_odeme_iptali_onayla(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    oid = ode(hazir, [tid]).json()["id"]
    r = hazir.k["muhasebe"].post(f"{API}/odemeler/{oid}/iptal-talebi", {"neden": "Yanlış teslimat"}, format="json")
    assert r.status_code == 201
    assert hazir.k["yonetici"].post(f"{API}/talepler/{r.json()['id']}/onayla", {}, format="json").status_code == 200
    assert hazir.get(f"/odemeler/{oid}")["durum"] == "IPTAL_EDILDI"
    assert hazir.get(f"/teslimatlar/{tid}")["durum"] == "KABUL_EDILDI"


def test_kk65_kabul_sonrasi_agirlik_hatasi_fark_kaydi(hazir):
    uid = hazir.uretici()
    tid = hazir.kabul_edilmis(uid)
    ode(hazir, [tid])
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/duzeltme-talebi",
                                 {"alan": "brut_kg", "yeni_deger": "950.0", "neden": "Kantar hatası"}, format="json")
    assert r.status_code == 201
    assert hazir.k["yonetici"].post(f"{API}/talepler/{r.json()['id']}/onayla", {}, format="json").status_code == 200
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["brut_kg"] == "1050.0" and t["durum"] == "ODENDI"
    assert hazir.get("/stok")["kuru"]["1"] == "900.0"
    eks = hazir.get(f"/ureticiler/{uid}/ekstre", kim="muhasebe")
    assert eks["borc_bakiyesi"] == "29340.00"


def test_kk66_stok_cikisi(hazir):
    hazir.kabul_edilmis(hazir.uretici(), brut="550.0", dara="50.0", olcum=("70", "5", "9"))
    r = hazir.k["yonetici"].post(f"{API}/stok/cikis", {"tur": "kuru", "sinif": "2", "miktar_kg": "200.0",
                                                       "neden": "satis"}, format="json")
    assert r.status_code == 201
    assert hazir.get("/stok")["kuru"]["2"] == "300.0"


def test_kk67_stok_eksiye_dusmez(hazir):
    hazir.kabul_edilmis(hazir.uretici(), brut="350.0", dara="50.0", olcum=("70", "5", "9"))
    r = hazir.k["yonetici"].post(f"{API}/stok/cikis", {"tur": "kuru", "sinif": "2", "miktar_kg": "400.0",
                                                       "neden": "satis"}, format="json")
    assert r.status_code == 409 and hata(r) == "STOK_YETERSIZ"
    assert hazir.get("/stok")["kuru"]["2"] == "300.0"


def test_kk88_eksik_odeme_farki_once_borctan_dusulur_kalani_odenir(hazir):
    uid = hazir.uretici()
    tid = hazir.kabul_edilmis(uid)
    ode(hazir, [tid])
    hazir.k["muhasebe"].post(f"{API}/ureticiler/{uid}/avans", {"tutar": "500.00"}, format="json")
    r = hazir.k["muhasebe"].post(f"{API}/teslimatlar/{tid}/duzeltme-talebi",
                                 {"alan": "birim_fiyat", "yeni_deger": "302.00", "neden": "Fiyat yanlış girilmiş"},
                                 format="json")
    assert r.status_code == 201
    assert hazir.k["yonetici"].post(f"{API}/talepler/{r.json()['id']}/onayla", {}, format="json").status_code == 200
    # 293.350,00 ödendi; doğrusu 295.306,00 → 1.956,00 eksik; 500,00 borçtan düşülür, 1.456,00 ödenir
    assert hazir.get(f"/ureticiler/{uid}/ekstre", kim="muhasebe")["borc_bakiyesi"] == "0.00"
    farklar = [k for k in hazir.get("/raporlar/odenmemis", kim="muhasebe") if k["tur"] == "FARK"]
    assert len(farklar) == 1 and farklar[0]["odenecek"] == "1456.00"
    r = hazir.k["muhasebe"].post(f"{API}/odemeler", {"fark_idleri": [farklar[0]["id"]], "yontem": "nakit"},
                                 format="json")
    assert r.status_code == 201 and r.json()["tutar"] == "1456.00"
    r = hazir.k["muhasebe"].post(f"{API}/odemeler", {"fark_idleri": [farklar[0]["id"]], "yontem": "nakit"},
                                 format="json")
    assert r.status_code == 409 and hata(r) == "ZATEN_ODENDI"
