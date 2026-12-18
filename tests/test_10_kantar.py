"""KK-89–KK-97 · Kantar portu ve kantar simülatörü (B-10). Testlerde kantar sabit değer döndürür."""
from decimal import Decimal

from conftest import API, hata


def simulator_kipi(s):
    assert s.k["yonetici"].put(f"{API}/tartim-ayari", {"kaynak": "simulator"}, format="json").status_code == 200


def oku(s, olcum):
    k = s.k["kantarci"]
    assert k.post(f"{API}/kantar/basla", {"olcum": olcum}, format="json").status_code == 200
    return k.post(f"{API}/kantar/oku", {"olcum": olcum}, format="json")


def teslimat(s, uid, **alanlar):
    govde = {"uretici_id": uid, "tur": "kuru", "getiren_kendisi": True}
    govde.update(alanlar)
    return s.k["kantarci"].post(f"{API}/teslimatlar", govde, format="json")


def test_kk89_sabitlenmemis_deger_kabul_edilmez(hazir, test_kantari):
    simulator_kipi(hazir)
    test_kantari.sabit = False
    r = oku(hazir, "brut")
    assert r.status_code == 409 and hata(r) == "KANTAR_SABIT_DEGIL"


def test_kk90_kantardan_okunan_tartim(hazir):
    simulator_kipi(hazir)
    b, d = oku(hazir, "brut"), oku(hazir, "dara")
    assert b.status_code == 201 and b.json()["deger"] == "1050.0" and d.json()["deger"] == "50.0"
    r = teslimat(hazir, hazir.uretici(), brut_okuma_id=b.json()["okuma_id"], dara_okuma_id=d.json()["okuma_id"])
    assert r.status_code == 201, r.content
    t = r.json()
    assert t["net_kg"] == "1000.0" and t["brut_kaynak"] == "kantar" and t["elle_girildi"] is False


def test_kk91_kantar_calisirken_elle_brut_reddedilir(hazir):
    simulator_kipi(hazir)
    r = teslimat(hazir, hazir.uretici(), brut_kg="1050.0", dara_kg="50.0")
    assert r.status_code == 409 and hata(r) == "KANTAR_KULLANILMALI"


def test_kk92_kantara_baglanilamazsa_elle_ve_isaretli(hazir, test_kantari):
    simulator_kipi(hazir)
    test_kantari.acik = False
    r = hazir.k["kantarci"].post(f"{API}/kantar/basla", {"olcum": "brut"}, format="json")
    assert r.status_code == 503 and hata(r) == "KANTAR_YOK"
    r = teslimat(hazir, hazir.uretici(), brut_kg="1050.0", dara_kg="50.0")
    assert r.status_code == 201
    assert r.json()["brut_kaynak"] == "elle" and r.json()["elle_girildi"] is True
    iz = hazir.get(f"/denetim-izi?nesne=teslimat&id={r.json()['id']}")
    assert any(k["islem"] == "elle_girildi" for k in iz)


def test_kk93_ayar_elle_ise_elle_giris(hazir):
    r = teslimat(hazir, hazir.uretici(), brut_kg="1050.0", dara_kg="50.0")  # sistem fikstürü elle kipinde
    assert r.status_code == 201 and r.json()["elle_girildi"] is True
    r = hazir.k["kantarci"].post(f"{API}/kantar/oku", {"olcum": "brut"}, format="json")
    assert r.status_code == 409 and hata(r) == "KANTAR_KAPALI"


def test_kk94_okuma_tek_kez_kullanilir(hazir):
    simulator_kipi(hazir)
    uid = hazir.uretici()
    oid = oku(hazir, "brut").json()["okuma_id"]
    assert teslimat(hazir, uid, brut_okuma_id=oid, dara_kg="50.0").status_code == 201
    r = teslimat(hazir, uid, brut_okuma_id=oid, dara_kg="50.0")
    assert r.status_code == 409 and hata(r) == "OKUMA_GECERSIZ"


def test_kk95_dara_her_zaman_elle_girilebilir(hazir):
    simulator_kipi(hazir)
    oid = oku(hazir, "brut").json()["okuma_id"]
    r = teslimat(hazir, hazir.uretici(), brut_okuma_id=oid, dara_kg="40.0")
    assert r.status_code == 201
    t = r.json()
    assert t["brut_kaynak"] == "kantar" and t["dara_kaynak"] == "elle" and t["elle_girildi"] is True


def test_kk96_simulator_oynar_sonra_sabitlenir_ve_sabit_deger_dondurur():
    import kantar_simulator as ks
    sim = ks.Simulator(sabit={"brut": "1050.0"}, sure=3.0)
    sim.basla("brut", 0.0)
    _, sabit = sim.anlik(1.0)
    assert sabit is False
    assert sim.anlik(3.1) == (Decimal("1050.0"), True)
    rastgele = ks.Simulator(sure=3.0)
    for _ in range(50):
        rastgele.basla("brut", 0.0)
        d, _ = rastgele.anlik(5.0)
        assert Decimal("150") <= d <= Decimal("2000") and d == d.quantize(Decimal("0.1"))
        rastgele.basla("dara", 0.0)
        dara, _ = rastgele.anlik(5.0)
        assert dara < d


def test_kk97_kantar_ayni_anda_tek_tartim_yapar(hazir):
    """Brüt okunurken dara tartımı başlatılırsa kantar dara tartar; brüt okuması reddedilir,
    dara tartımının değeri brüt olarak kaydedilemez."""
    simulator_kipi(hazir)
    k = hazir.k["kantarci"]
    assert k.post(f"{API}/kantar/basla", {"olcum": "brut"}, format="json").status_code == 200
    assert k.post(f"{API}/kantar/basla", {"olcum": "dara"}, format="json").status_code == 200
    anlik = k.get(f"{API}/kantar/anlik")
    assert anlik.json()["olcum"] == "dara"
    r = k.post(f"{API}/kantar/oku", {"olcum": "brut"}, format="json")
    assert r.status_code == 409 and hata(r) == "KANTAR_OLCUM_FARKLI"
    assert k.post(f"{API}/kantar/oku", {"olcum": "dara"}, format="json").status_code == 201


def test_kk97_simulator_hangi_tartimi_yaptigini_bildirir():
    from kantar_simulator import Simulator
    sim = Simulator(sabit={"brut": "1050.0", "dara": "50.0"}, sure=3.0)
    assert sim.olcum is None
    sim.basla("brut", 0.0)
    sim.basla("dara", 1.0)
    assert sim.olcum == "dara" and sim.anlik(5.0) == (Decimal("50.0"), True)
