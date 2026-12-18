"""KK-68–KK-85 · Raporlar, randevu ve temel gereksinimler (B-37–B-57)"""
import pytest
from conftest import API, BUGUN, TZ, hata, giris


def randevu(s, uid, saat_, kim="kantarci", tarih=BUGUN):
    return s.k[kim].post(f"{API}/randevular", {"uretici_id": uid, "baslangic": f"{tarih}T{saat_}:00{TZ}"},
                         format="json")


# --- Raporlar ---
def test_kk68_odenmemis_teslimatlar(hazir):
    uid = hazir.uretici()
    t1, t2 = hazir.kabul_edilmis(uid), hazir.kabul_edilmis(uid)
    hazir.k["muhasebe"].post(f"{API}/odemeler", {"teslimat_idleri": [t1], "yontem": "nakit"}, format="json")
    liste = hazir.get("/raporlar/odenmemis", kim="muhasebe")
    assert [t["id"] for t in liste if t["tur"] == "TESLIMAT"] == [t2]


def test_kk69_ekstre_borc_bakiyesi(sistem):
    sistem.fiyat_gir("kuru", "6.00", "5.00", "4.00")
    uid = sistem.uretici()
    sistem.k["muhasebe"].post(f"{API}/ureticiler/{uid}/avans", {"tutar": "10000.00"}, format="json")
    sistem.kabul_edilmis(uid, brut="1000.0", dara="0.0")
    e = sistem.get(f"/ureticiler/{uid}/ekstre", kim="muhasebe")
    assert e["borc_bakiyesi"] == "4000.00"
    turler = {h["tur"] for h in e["hareketler"]}
    assert {"AVANS", "TESLIMAT", "MAHSUP"} <= turler


def test_kk70_muhasebe_stok_raporunu_goremez(hazir):
    r = hazir.k["muhasebe"].get(f"{API}/raporlar/stok")
    assert r.status_code == 403 and hata(r) == "YETKI_YOK"


def uretici_hesabi(s, uid, sifre="Gecici-1234"):
    r = s.k["kantarci"].post(f"{API}/ureticiler/{uid}/hesap", {"gecici_sifre": sifre}, format="json")
    assert r.status_code == 201, r.content
    return r.json()["kullanici_adi"]


def uretici_giris(s, uid):
    ad = uretici_hesabi(s, uid)
    c = giris(ad, "Gecici-1234")
    r = c.post(f"{API}/auth/sifre-degistir", {"eski_sifre": "Gecici-1234", "yeni_sifre": "Kendi-Sifrem9"},
               format="json")
    assert r.status_code == 200
    return giris(ad, "Kendi-Sifrem9")


def test_kk71_uretici_baskasinin_ekstresini_goremez(sistem):
    a, b = sistem.uretici(), sistem.uretici()
    c = uretici_giris(sistem, a)
    assert c.get(f"{API}/ureticiler/{a}/ekstre").status_code == 200
    r = c.get(f"{API}/ureticiler/{b}/ekstre")
    assert r.status_code == 403 and hata(r) == "YETKI_YOK"


# --- Randevu (örnek: 08:00–18:00, kapasite 2) ---
def test_kk72_yedi_gunden_ileri_randevu_yok(sistem):
    r = randevu(sistem, sistem.uretici(), "10:00", tarih="2026-11-29")
    assert r.status_code == 400 and hata(r) == "RANDEVU_UZAK"
    assert randevu(sistem, sistem.uretici(), "10:00", tarih="2026-11-28").status_code == 201


def test_kk73_dolu_dilim(sistem):
    for _ in range(2):
        assert randevu(sistem, sistem.uretici(), "10:00").status_code == 201
    r = randevu(sistem, sistem.uretici(), "10:00")
    assert r.status_code == 409 and hata(r) == "DILIM_DOLU"


def test_kk74_bir_saatten_az_kala_iptal_yok(sistem):
    rid = randevu(sistem, sistem.uretici(), "10:00").json()["id"]
    sistem.saat("09:10")
    r = sistem.k["kantarci"].post(f"{API}/randevular/{rid}/iptal", {}, format="json")
    assert r.status_code == 409 and hata(r) == "IPTAL_SURESI_GECTI"


def test_kk75_iptal_edilen_yer_yeniden_acilir(sistem):
    r1 = randevu(sistem, sistem.uretici(), "10:00").json()
    randevu(sistem, sistem.uretici(), "10:00")
    sistem.saat("08:30")
    assert sistem.k["kantarci"].post(f"{API}/randevular/{r1['id']}/iptal", {}, format="json").status_code == 200
    assert randevu(sistem, sistem.uretici(), "10:00").status_code == 201


def test_kk76_teslimat_acilinca_geldi(hazir):
    uid = hazir.uretici()
    rid = randevu(hazir, uid, "10:00").json()["id"]
    hazir.saat("10:12")
    hazir.teslimat(uid)
    assert hazir.get(f"/randevular/{rid}", kim="kantarci")["durum"] == "GELDI"


def test_kk77_dilim_bitince_gelmedi(sistem):
    rid = randevu(sistem, sistem.uretici(), "10:00").json()["id"]
    sistem.saat("10:30")
    assert sistem.get(f"/randevular/{rid}", kim="kantarci")["durum"] == "GELMEDI"


def test_kk78_pasif_uretici_giris_ve_randevu_yok(sistem):
    uid = sistem.uretici()
    ad = uretici_hesabi(sistem, uid)
    sistem.k["yonetici"].post(f"{API}/ureticiler/{uid}/pasiflestir", {}, format="json")
    r = sistem.k["kantarci"].post(f"{API}/auth/giris", {"kullanici_adi": ad, "sifre": "Gecici-1234"}, format="json")
    assert r.status_code == 403 and hata(r) == "URETICI_PASIF"
    r = randevu(sistem, uid, "10:00")
    assert r.status_code == 409 and hata(r) == "URETICI_PASIF"


def test_kk79_uretici_bilgisini_degistiremez(sistem):
    uid = sistem.uretici()
    c = uretici_giris(sistem, uid)
    u = c.get(f"{API}/ureticiler/{uid}").json()
    r = c.patch(f"{API}/ureticiler/{uid}", {"telefon": "05000000000", "surum": u["surum"]}, format="json")
    assert r.status_code == 403
    r = c.put(f"{API}/ureticiler/{uid}/iban", {"iban": "TR000000000000000000000009"}, format="json")
    assert r.status_code == 403


def test_kk80_gecici_sifre_ilk_giriste_degisir(sistem):
    uid = sistem.uretici()
    ad = uretici_hesabi(sistem, uid)
    c = giris(ad, "Gecici-1234")
    r = c.post(f"{API}/randevular", {"baslangic": f"{BUGUN}T10:00:00{TZ}"}, format="json")
    assert r.status_code == 403 and hata(r) == "SIFRE_DEGISTIRILMELI"
    r = sistem.k["kantarci"].post(f"{API}/ureticiler/{uid}/gecici-sifre", {"gecici_sifre": "Yeni-Gecici-1"},
                                  format="json")
    assert r.status_code == 200
    iz = sistem.get(f"/denetim-izi?nesne=uretici&id={uid}")
    assert any(k["alan"] == "sifre_sifirlama" for k in iz)


# --- Temel gereksinimler ---
@pytest.mark.parametrize("yol", ["/teslimatlar/{tid}", "/ureticiler/{uid}", "/odemeler/{oid}", "/denetim-izi/1"])
def test_kk81_silme_yok(hazir, yol):
    uid = hazir.uretici()
    tid = hazir.kabul_edilmis(uid)
    oid = hazir.k["muhasebe"].post(f"{API}/odemeler", {"teslimat_idleri": [tid], "yontem": "nakit"},
                                   format="json").json()["id"]
    r = hazir.k["yonetici"].delete(API + yol.format(tid=tid, uid=uid, oid=oid))
    assert r.status_code == 405 and hata(r) == "SILME_YOK"


def test_kk82_eszamanli_duzenlemede_ikincisi_reddedilir(sistem):
    uid = sistem.uretici()
    u1 = sistem.get(f"/ureticiler/{uid}", kim="kantarci")
    u2 = sistem.get(f"/ureticiler/{uid}", kim="kantarci2")
    r = sistem.k["kantarci"].patch(f"{API}/ureticiler/{uid}", {"telefon": "05001111111", "surum": u1["surum"]},
                                   format="json")
    assert r.status_code == 200
    r = sistem.k["kantarci2"].patch(f"{API}/ureticiler/{uid}", {"telefon": "05002222222", "surum": u2["surum"]},
                                    format="json")
    assert r.status_code == 409 and hata(r) == "KAYIT_DEGISTI"
    assert sistem.get(f"/ureticiler/{uid}")["telefon"] == "05001111111"


@pytest.mark.skip(reason="KK-83 performans testi: yük testiyle (10 eşzamanlı kullanıcı) ayrıca ölçülür")
def test_kk83_performans():
    pass


@pytest.mark.skip(reason="KK-84 kullanılabilirlik testi: kullanıcıyla elle ve süre ölçülerek yapılır")
def test_kk84_kullanilabilirlik():
    pass


def test_kk85_tartim_ani_elle_girilemez(hazir):
    uid = hazir.uretici()
    hazir.saat("11:00")
    r = hazir.k["kantarci"].post(f"{API}/teslimatlar", {"uretici_id": uid, "tur": "kuru", "brut_kg": "1050.0",
                                                        "dara_kg": "50.0", "getiren_kendisi": True,
                                                        "tartim_ani": f"{BUGUN}T09:30:00{TZ}"}, format="json")
    assert r.status_code == 400 and hata(r) == "GECERSIZ_ALAN"


def test_kk86_uc_hatali_denemede_5_dakika_kilit(sistem):
    from rest_framework.test import APIClient
    c = APIClient()
    for _ in range(3):
        r = c.post(f"{API}/auth/giris", {"kullanici_adi": "kantarci", "sifre": "yanlis"}, format="json")
        assert r.status_code == 401 and hata(r) == "GIRIS_HATALI"
    sistem.saat("09:03")
    r = c.post(f"{API}/auth/giris", {"kullanici_adi": "kantarci", "sifre": "kantarci-Sifre1"}, format="json")
    assert r.status_code == 403 and hata(r) == "HESAP_KILITLI"
    sistem.saat("09:06")
    r = c.post(f"{API}/auth/giris", {"kullanici_adi": "kantarci", "sifre": "kantarci-Sifre1"}, format="json")
    assert r.status_code == 200


def test_kk87_uretici_kullanici_adi_uretici_numarasi(sistem):
    import re
    uid = sistem.uretici(tc="12345678901")
    ad = uretici_hesabi(sistem, uid)
    assert re.fullmatch(r"U-\d{5}", ad) and ad != "12345678901"
    assert sistem.get(f"/ureticiler/{uid}", kim="kantarci")["uretici_no"] == ad


# --- Ekranların kullandığı okuma uç noktaları (sözleşme ek-1) ---
def test_ek_uretici_arama_ve_rol_gorunurlugu(sistem):
    uid = sistem.uretici(tc="12345678901")
    no = sistem.get(f"/ureticiler/{uid}", kim="kantarci")["uretici_no"]
    for ara in ("12345678901", no, "Üretici"):
        sonuc = sistem.get(f"/ureticiler?ara={ara}", kim="kantarci")
        assert [u["id"] for u in sonuc] == [uid]
    r = sistem.k["kalite"].get(f"{API}/ureticiler?ara=Üretici")
    assert r.status_code == 403


def test_ek_teslimat_listesi_durum_filtresi(hazir):
    uid = hazir.uretici()
    t1 = hazir.teslimat(uid)
    t2 = hazir.kabul_edilmis(uid)
    bekleyen = hazir.get("/teslimatlar?durum=TARTILDI,SINIFLANDIRILDI", kim="kalite")
    assert [t["id"] for t in bekleyen] == [t1]
    assert "tc_kimlik_no" not in bekleyen[0]["uretici"]


def test_ek_acik_talepler_ve_ben(hazir):
    tid = hazir.teslimat(hazir.uretici())
    hazir.k["kantarci"].post(f"{API}/teslimatlar/{tid}/duzeltme-talebi",
                             {"alan": "brut_kg", "yeni_deger": "1100.0", "neden": "Hata"}, format="json")
    acik = hazir.get("/talepler?durum=ACIK")
    assert len(acik) == 1 and acik[0]["acan"] == "kantarci"
    assert hazir.get("/auth/ben", kim="kalite")["rol"] == "kalite_kontrolcu"
