"""KK-106–KK-113 · Komisyoncu satışı (B-59–B-61). Genel stok çıkışı (B-35, KK-66/67) değişmedi."""
from conftest import API, hata


def alici(s, ad="Gaziantep Kuruyemiş", sehir="Gaziantep"):
    r = s.k["yonetici"].post(f"{API}/alicilar", {"ad": ad, "sehir": sehir, "telefon": "03420000000"}, format="json")
    assert r.status_code == 201, r.content
    return r.json()["id"]


def sat(s, aid, miktar="200.0", fiyat="310.50", tur="kuru", sinif="2", kim="yonetici"):
    return s.k[kim].post(f"{API}/satislar", {"alici_id": aid, "tur": tur, "sinif": sinif, "miktar_kg": miktar,
                                             "kg_fiyat": fiyat}, format="json")


def stoklu(s):
    """Stokta 500,0 kg kuru 2. sınıf olan sistem."""
    s.kabul_edilmis(s.uretici(), brut="550.0", dara="50.0", olcum=("70", "5", "9"))
    return s


def test_kk106_komisyoncu_satisi_tutar_ve_stok(hazir):
    stoklu(hazir)
    r = sat(hazir, alici(hazir), miktar="200.5", fiyat="310.55")
    assert r.status_code == 201, r.content
    x = r.json()
    assert x["tutar"] == "62265.28"  # 200,5 × 310,55 = 62.265,275 → yarım yukarı (B-42)
    assert x["alici"]["sehir"] == "Gaziantep" and x["durum"] == "GECERLI"
    assert hazir.get("/stok")["kuru"]["2"] == "299.5"


def test_kk107_satis_stoktan_fazla_olamaz(hazir):
    stoklu(hazir)
    r = sat(hazir, alici(hazir), miktar="500.1")
    assert r.status_code == 409 and hata(r) == "STOK_YETERSIZ"
    assert hazir.get("/stok")["kuru"]["2"] == "500.0"


def test_kk108_alici_zorunlu_ve_aktif_olmali(hazir):
    stoklu(hazir)
    r = sat(hazir, 9999)
    assert r.status_code == 404 and hata(r) == "ALICI_YOK"
    aid = alici(hazir)
    a = hazir.get(f"/alicilar/{aid}")
    assert hazir.k["yonetici"].patch(f"{API}/alicilar/{aid}", {"aktif": False, "surum": a["surum"]},
                                     format="json").status_code == 200
    r = sat(hazir, aid)
    assert r.status_code == 409 and hata(r) == "ALICI_PASIF"


def test_kk109_ayni_sehirde_ayni_adla_ikinci_alici_acilamaz(hazir):
    alici(hazir)
    r = hazir.k["yonetici"].post(f"{API}/alicilar", {"ad": "gaziantep Kuruyemiş", "sehir": "gaziantep",
                                                     "telefon": "0"}, format="json")
    assert r.status_code == 409 and hata(r) == "ALICI_KAYITLI"
    assert alici(hazir, sehir="Kahramanmaraş")  # başka şehirde aynı ad olabilir


def test_kk110_fiyat_ve_miktar_dogrulanir(hazir):
    stoklu(hazir)
    aid = alici(hazir)
    assert hata(sat(hazir, aid, fiyat="0")) == "GECERSIZ_ALAN"
    assert hata(sat(hazir, aid, fiyat="310.555")) == "GECERSIZ_ALAN"
    assert hata(sat(hazir, aid, miktar="10.25")) == "ONDALIK_FAZLA"
    assert hazir.get("/stok")["kuru"]["2"] == "500.0"


def test_kk111_satis_silinmez_iptal_edilir_stok_geri_doner(hazir):
    stoklu(hazir)
    sid = sat(hazir, alici(hazir)).json()["id"]
    r = hazir.k["yonetici"].delete(f"{API}/satislar/{sid}")
    assert r.status_code == 405 and hata(r) == "SILME_YOK"
    r = hazir.k["yonetici"].post(f"{API}/satislar/{sid}/iptal", {}, format="json")
    assert r.status_code == 400 and hata(r) == "NEDEN_GEREKLI"
    r = hazir.k["yonetici"].post(f"{API}/satislar/{sid}/iptal", {"neden": "Yanlış sınıf girildi"}, format="json")
    assert r.status_code == 200 and r.json()["durum"] == "IPTAL"
    assert hazir.get("/stok")["kuru"]["2"] == "500.0"
    r = hazir.k["yonetici"].post(f"{API}/satislar/{sid}/iptal", {"neden": "tekrar"}, format="json")
    assert r.status_code == 409 and hata(r) == "DURUM_GECERSIZ"
    iz = hazir.get(f"/denetim-izi?nesne=satis&id={sid}")
    assert [k["islem"] for k in iz] == ["olusturuldu", "iptal"]


def test_kk112_satisi_yalnizca_yonetici_yapar(hazir):
    stoklu(hazir)
    aid = alici(hazir)
    for kim in ("kantarci", "muhasebe", "kalite"):
        assert sat(hazir, aid, kim=kim).status_code == 403
    assert hazir.k["muhasebe"].get(f"{API}/alicilar").status_code == 403


def test_kk113_satis_listesi_ve_stok_hareketi(hazir):
    stoklu(hazir)
    aid = alici(hazir)
    sid = sat(hazir, aid, miktar="100.0").json()["id"]
    l = hazir.get(f"/satislar?alici_id={aid}")
    assert [x["id"] for x in l] == [sid]
    h = hazir.get("/raporlar/stok")["hareketler"]
    assert h[-1]["neden"] == "komisyoncu_satisi" and h[-1]["satis_id"] == sid and h[-1]["miktar_kg"] == "-100.0"
