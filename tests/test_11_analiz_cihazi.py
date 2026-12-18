"""KK-98–KK-105 · Analiz cihazı portu ve analiz cihazı simülatörü (B-14). Testlerde cihaz sabit değer döndürür."""
from decimal import Decimal

from conftest import API, hata


def cihaz_kipi(s):
    assert s.k["yonetici"].put(f"{API}/olcum-ayari", {"kaynak": "simulator"}, format="json").status_code == 200


def oku(s, tid):
    k = s.k["kalite"]
    assert k.post(f"{API}/analiz/basla", {"teslimat_id": tid}, format="json").status_code == 200
    return k.post(f"{API}/analiz/oku", {"teslimat_id": tid}, format="json")


def olcum_kaydet(s, tid, okuma_id):
    return s.k["kalite"].post(f"{API}/teslimatlar/{tid}/olcum", {"okuma_id": okuma_id}, format="json")


def test_kk98_hazir_olmayan_sonuc_kabul_edilmez(hazir, test_cihazi):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    test_cihazi.hazir = False
    r = oku(hazir, tid)
    assert r.status_code == 409 and hata(r) == "CIHAZ_HAZIR_DEGIL"


def test_kk99_cihazdan_okunan_olcum(hazir):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    r = oku(hazir, tid)
    assert r.status_code == 201 and r.json()["citlak"] == "85.0" and r.json()["nem"] == "6.0"
    r = olcum_kaydet(hazir, tid, r.json()["okuma_id"])
    assert r.status_code == 200 and r.json()["sinif"] == "1"
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["olcumler"][-1]["kaynak"] == "cihaz" and t["olcum_elle"] is False


def test_kk100_cihaz_calisirken_elle_olcum_reddedilir(hazir):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    r = hazir.olcum(tid, "85", "2", "6")
    assert r.status_code == 409 and hata(r) == "CIHAZ_KULLANILMALI"


def test_kk101_cihaz_yoksa_elle_girilir_ve_isaretlenir(hazir, test_cihazi):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    test_cihazi.acik = False
    r = hazir.k["kalite"].post(f"{API}/analiz/basla", {"teslimat_id": tid}, format="json")
    assert r.status_code == 503 and hata(r) == "CIHAZ_YOK"
    r = hazir.olcum(tid, "70", "5", "8")
    assert r.status_code == 200 and r.json()["sinif"] == "2"
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["olcumler"][-1]["kaynak"] == "elle" and t["olcum_elle"] is True
    iz = hazir.get(f"/denetim-izi?nesne=teslimat&id={tid}")
    assert any(k["islem"] == "elle_girildi" and k["alan"] == "olcum_kaynagi" for k in iz)


def test_kk102_okuma_tek_teslimatta_bir_kez_kullanilir(hazir):
    cihaz_kipi(hazir)
    u = hazir.uretici()
    t1, t2 = hazir.teslimat(u), hazir.teslimat(u)
    okuma = oku(hazir, t1).json()["okuma_id"]
    r = olcum_kaydet(hazir, t2, okuma)  # başka teslimatın numunesi
    assert r.status_code == 409 and hata(r) == "OKUMA_GECERSIZ"
    assert olcum_kaydet(hazir, t1, okuma).status_code == 200
    hazir.k["kantarci"].post(f"{API}/teslimatlar/{t1}/itiraz", {}, format="json")
    r = olcum_kaydet(hazir, t1, okuma)  # aynı okuma ikinci ölçümde kullanılamaz
    assert r.status_code == 409 and hata(r) == "OKUMA_GECERSIZ"


def test_kk103_cihaz_ayni_anda_tek_numune(hazir):
    cihaz_kipi(hazir)
    u = hazir.uretici()
    t1, t2 = hazir.teslimat(u), hazir.teslimat(u)
    k = hazir.k["kalite"]
    k.post(f"{API}/analiz/basla", {"teslimat_id": t1}, format="json")
    r = k.post(f"{API}/analiz/oku", {"teslimat_id": t2}, format="json")
    assert r.status_code == 409 and hata(r) == "CIHAZ_NUMUNE_FARKLI"


def test_kk104_cihaz_okumasi_yalnizca_kalite_kontrolcu(hazir):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    r = hazir.k["kantarci"].post(f"{API}/analiz/basla", {"teslimat_id": tid}, format="json")
    assert r.status_code == 403
    r = hazir.k["kantarci"].put(f"{API}/olcum-ayari", {"kaynak": "elle"}, format="json")
    assert r.status_code == 403


def test_kk105_cihaz_olcumu_duzeltme_talebiyle_duzeltilir(hazir, test_cihazi):
    cihaz_kipi(hazir)
    tid = hazir.teslimat(hazir.uretici())
    test_cihazi.degerler = {"citlak": Decimal("70.0"), "kusurlu": Decimal("5.0"), "nem": Decimal("8.0")}
    assert olcum_kaydet(hazir, tid, oku(hazir, tid).json()["okuma_id"]).json()["sinif"] == "2"
    r = hazir.k["kalite"].post(f"{API}/teslimatlar/{tid}/duzeltme-talebi", {
        "alan": "olcum", "yeni_deger": {"citlak": "85", "kusurlu": "2", "nem": "6"}, "neden": "Numune karışmış"},
        format="json")
    assert r.status_code == 201, r.content
    assert hazir.get(f"/teslimatlar/{tid}")["sinif"] == "2"  # onaydan önce değişmez
    assert hazir.k["yonetici"].post(f"{API}/talepler/{r.json()['id']}/onayla", {}, format="json").status_code == 200
    t = hazir.get(f"/teslimatlar/{tid}")
    assert t["sinif"] == "1" and t["olcumler"][-1]["kaynak"] == "duzeltme"
    assert [o["gecerli"] for o in t["olcumler"]] == [False, True]
