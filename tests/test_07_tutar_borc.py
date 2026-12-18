"""KK-51–KK-58 · Tutar, kesinti, avans ve borç (B-24–B-28, B-42, B-48) · Örnek kesintiler Ek-A"""
import pytest
from conftest import API, hata, paralel


def avans(s, uid, tutar):
    return s.k["muhasebe"].post(f"{API}/ureticiler/{uid}/avans", {"tutar": tutar}, format="json")


def borc(s, uid):
    return s.get(f"/ureticiler/{uid}/ekstre", kim="muhasebe")["borc_bakiyesi"]


def test_kk51_tutar_ve_kesintiler(hazir):
    tid = hazir.kabul_edilmis(hazir.uretici())
    h = hazir.get(f"/teslimatlar/{tid}")["hesap"]
    assert h["teslimat_tutari"] == "300000.00"
    assert {k["ad"]: k["tutar"] for k in h["kesintiler"]} == {"Stopaj": "6000.00", "Borsa tescil": "600.00",
                                                              "Çuval": "50.00"}
    assert h["kesinti_toplami"] == "6650.00" and h["odenecek"] == "293350.00"


def test_kk52_yarim_kurus_yukari_yuvarlanir(sistem):
    sistem.fiyat_gir("kuru", "187.35", "180.00", "170.00")
    tid = sistem.teslimat(sistem.uretici(), brut="512.5", dara="0.0")
    sistem.olcum(tid, "85", "2", "6")
    assert sistem.get(f"/teslimatlar/{tid}")["hesap"]["teslimat_tutari"] == "96016.88"


def test_kk53_kesinti_tutari_asarsa_sifir_ve_borc(hazir):
    uid = hazir.uretici()
    tid = hazir.kabul_edilmis(uid, tur="yas", brut="0.2", dara="0.0", olcum=("45", "8", "48"))
    h = hazir.get(f"/teslimatlar/{tid}")["hesap"]
    assert h["teslimat_tutari"] == "24.00" and h["kesinti_toplami"] == "50.53"
    assert h["odenecek"] == "0.00" and h["borca_eklenen"] == "26.53"
    assert borc(hazir, uid) == "26.53"


def test_kk54_tartim_anindaki_kesinti_orani(sistem):
    sistem.ornek_fiyatlar()
    ids = sistem.ornek_kesintiler()
    uid = sistem.uretici()
    sistem.saat("13:50")
    tid = sistem.teslimat(uid)
    sistem.saat("14:00")
    r = sistem.k["yonetici"].patch(f"{API}/kesintiler/{ids['Stopaj']}", {"deger": "3"}, format="json")
    assert r.status_code == 200
    sistem.saat("14:30")
    sistem.olcum(tid, "85", "2", "6")
    sistem.kabul(tid)
    stopaj = [k for k in sistem.get(f"/teslimatlar/{tid}")["hesap"]["kesintiler"] if k["ad"] == "Stopaj"][0]
    assert stopaj["tutar"] == "6000.00"


def test_kk55_muhasebe_kesinti_tablosunu_degistiremez(hazir):
    r = hazir.k["muhasebe"].post(f"{API}/kesintiler", {"ad": "Nakliye", "tip": "sabit", "deger": "10.00"},
                                 format="json")
    assert r.status_code == 403 and hata(r) == "YETKI_YOK"


def test_kk56_avans_borca_yazilir(hazir):
    uid = hazir.uretici()
    assert avans(hazir, uid, "10000.00").status_code == 201
    assert borc(hazir, uid) == "10000.00"


def test_kk57_kabul_aninda_mahsup(sistem):
    sistem.fiyat_gir("kuru", "6.00", "5.00", "4.00")
    uid = sistem.uretici()
    avans(sistem, uid, "10000.00")
    t1 = sistem.kabul_edilmis(uid, brut="1000.0", dara="0.0")
    h1 = sistem.get(f"/teslimatlar/{t1}")["hesap"]
    assert h1["mahsup"] == "6000.00" and h1["odenecek"] == "0.00" and borc(sistem, uid) == "4000.00"
    sistem.fiyat_gir("kuru", "7.00", "5.00", "4.00")
    t2 = sistem.kabul_edilmis(uid, brut="1000.0", dara="0.0")
    h2 = sistem.get(f"/teslimatlar/{t2}")["hesap"]
    assert h2["mahsup"] == "4000.00" and h2["odenecek"] == "3000.00" and borc(sistem, uid) == "0.00"


@pytest.mark.eszamanli
@pytest.mark.django_db(transaction=True)
def test_kk58_eszamanli_kabullerde_borc_iki_kez_dusulmez(sistem):
    sistem.fiyat_gir("kuru", "4.00", "3.00", "2.00")
    uid = sistem.uretici()
    avans(sistem, uid, "5000.00")
    tids = []
    for _ in range(2):
        t = sistem.teslimat(uid, brut="1000.0", dara="0.0")
        sistem.olcum(t, "85", "2", "6")
        tids.append(t)
    paralel(lambda: sistem.kabul(tids[0], kim="kantarci"), lambda: sistem.kabul(tids[1], kim="kantarci2"))
    mahsuplar = sorted(sistem.get(f"/teslimatlar/{t}")["hesap"]["mahsup"] for t in tids)
    assert mahsuplar == ["1000.00", "4000.00"]
    assert borc(sistem, uid) == "0.00"
