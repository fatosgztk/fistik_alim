"""KK-114–KK-115 · Hesap kapatma güvenliği (B-02, B-58)"""
from conftest import API, hata, giris


def test_kk114_kendi_hesabi_ve_son_yonetici_kapatilamaz(sistem):
    y = sistem.k["yonetici"]
    liste = y.get(f"{API}/kullanicilar").json()
    ben = next(u for u in liste if u["kullanici_adi"] == "yonetici")
    # Yönetici kendi hesabını kapatamaz ve rolünü değiştiremez.
    r = y.patch(f"{API}/kullanicilar/{ben['id']}", {"aktif": False, "surum": ben["surum"]}, format="json")
    assert r.status_code == 409 and hata(r) == "KENDI_HESABI"
    r = y.patch(f"{API}/kullanicilar/{ben['id']}", {"rol": "muhasebe", "surum": ben["surum"]}, format="json")
    assert r.status_code == 409 and hata(r) == "KENDI_HESABI"
    # İkinci bir yönetici ilkini kapatabilir, ama kendi hesabını kapatamaz: en az bir aktif yönetici hep kalır.
    ikinci = y.post(f"{API}/kullanicilar", {"kullanici_adi": "yonetici2", "sifre": "Yonetici2-Sifre", "rol": "yonetici"},
                    format="json").json()
    y2 = giris("yonetici2", "Yonetici2-Sifre")
    r = y2.patch(f"{API}/kullanicilar/{ben['id']}", {"aktif": False, "surum": ben["surum"]}, format="json")
    assert r.status_code == 200 and r.json()["aktif"] is False
    r = y2.patch(f"{API}/kullanicilar/{ikinci['id']}", {"aktif": False, "surum": ikinci["surum"]}, format="json")
    assert r.status_code == 409 and hata(r) == "KENDI_HESABI"
    # Başka personelin hesabı kapatılabilir.
    kantarci = next(u for u in liste if u["rol"] == "kantarci")
    r = y2.patch(f"{API}/kullanicilar/{kantarci['id']}", {"aktif": False, "surum": kantarci["surum"]}, format="json")
    assert r.status_code == 200 and r.json()["aktif"] is False


def test_kk115_pasif_ureticinin_acik_oturumu_duser(hazir):
    uid = hazir.uretici()
    r = hazir.k["kantarci"].post(f"{API}/ureticiler/{uid}/hesap", {"gecici_sifre": "Gecici-1234"}, format="json")
    assert r.status_code in (200, 201), r.content
    no = hazir.get(f"/ureticiler/{uid}")["uretici_no"]
    u = giris(no, "Gecici-1234")
    assert u.post(f"{API}/auth/sifre-degistir", {"eski_sifre": "Gecici-1234", "yeni_sifre": "Uretici-1234"},
                  format="json").status_code == 200
    assert u.get(f"{API}/auth/ben").status_code == 200
    assert hazir.k["yonetici"].post(f"{API}/ureticiler/{uid}/pasiflestir", {}, format="json").status_code == 200
    assert u.get(f"{API}/auth/ben").status_code == 401
    r = u.post(f"{API}/auth/giris", {"kullanici_adi": no, "sifre": "Uretici-1234"}, format="json")
    assert r.status_code == 403 and hata(r) == "URETICI_PASIF"
