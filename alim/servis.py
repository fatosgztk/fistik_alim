"""İş kuralları. Her fonksiyonun yanında dayandığı karar numarası yazılıdır."""
from datetime import time, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.db.models import Sum
from django.utils import timezone

from .hata import Hata
from .models import (Ayar, Denetim, FarkAlacagi, Fiyat, Hareket, KaliteEsik, Kesinti, MesaiHaftalik, MesaiIstisna,
                     SINIFLAR, StokHareket, Talep)

TZ = ZoneInfo("Europe/Istanbul")
SIFIR = Decimal("0.00")


# ---------- zaman ve sayı ----------
def simdi():
    return timezone.now()


def yerel(dt):
    return dt.astimezone(TZ)


def para(d):
    return Decimal(d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)  # B-42


def para_s(d):
    return f"{para(d):.2f}"


def kg_s(d):
    return f"{Decimal(d).quantize(Decimal('0.1')):.1f}"


def ondalik(v, alan, basamak, fazla_kod="GECERSIZ_ALAN", zorunlu=True):
    if v is None or v == "":
        if zorunlu:
            raise Hata("ZORUNLU_ALAN", 400, f"{alan} zorunludur.", alan)
        return None
    if isinstance(v, bool):
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} geçersiz.", alan)
    if isinstance(v, int):
        v = str(v)
    if not isinstance(v, str):
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} metin olarak gönderilmelidir.", alan)
    try:
        d = Decimal(v.strip())
    except InvalidOperation:
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} sayı değil.", alan)
    if not d.is_finite():
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} geçersiz.", alan)
    us = d.as_tuple().exponent
    if us < 0 and -us > basamak:
        raise Hata(fazla_kod, 400, f"{alan} en fazla {basamak} ondalık olabilir.", alan)
    return d


def metin(veri, alan, zorunlu=True):
    v = veri.get(alan)
    if v is None or (isinstance(v, str) and not v.strip()):
        if zorunlu:
            raise Hata("ZORUNLU_ALAN", 400, f"{alan} zorunludur.", alan)
        return ""
    if not isinstance(v, str):
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} geçersiz.", alan)
    return v.strip()


def neden_al(veri):
    v = veri.get("neden")
    if not isinstance(v, str) or not v.strip():
        raise Hata("NEDEN_GEREKLI", 400, "Neden yazılması zorunludur.", "neden")
    return v.strip()


def tur_al(veri):
    t = veri.get("tur")
    if t not in ("kuru", "yas"):
        raise Hata("GECERSIZ_ALAN", 400, "tur kuru ya da yas olmalıdır.", "tur")
    return t


def sinif_al(veri):
    s = veri.get("sinif")
    if s not in SINIFLAR:
        raise Hata("GECERSIZ_ALAN", 400, "sinif 1, 2 ya da 3 olmalıdır.", "sinif")
    return s


# ---------- denetim izi (B-40) ----------
def iz(kullanici, nesne, nesne_id, islem, alan="", eski=None, yeni=None, neden=""):
    Denetim.objects.create(
        zaman=simdi(), kullanici=kullanici.username if kullanici else "sistem", nesne=nesne, nesne_id=nesne_id,
        islem=islem, alan=alan, eski=None if eski is None else str(eski), yeni=None if yeni is None else str(yeni),
        neden=neden)


# ---------- mesai (B-57) ----------
def mesai_araligi(tarih):
    k = MesaiIstisna.objects.filter(tarih=tarih).first() or MesaiHaftalik.objects.filter(gun=tarih.weekday()).first()
    if not k or k.kapali or not k.acilis or not k.kapanis:
        return None
    return k.acilis, k.kapanis


def mesai_acik(an):
    y = yerel(an)
    a = mesai_araligi(y.date())
    return bool(a) and a[0] <= y.time().replace(tzinfo=None) < a[1]  # başlangıç dahil, bitiş hariç


def saat_al(v, alan):
    try:
        s, d = v.split(":")
        return time(int(s), int(d))
    except Exception:
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} SS:DD biçiminde olmalıdır.", alan)


# ---------- fiyat (B-19–B-23) ----------
def bugunku_fiyatlar(tur, an):
    gun = yerel(an).date()
    sonuc = {}
    for s in SINIFLAR:
        f = (Fiyat.objects.filter(tur=tur, sinif=s, girilen_gun=gun, gecerlilik__lte=an)
             .order_by("-gecerlilik", "-id").first())
        if f:
            sonuc[s] = f
    return sonuc


def tartim_fiyati(tur, sinif, tartim_ani):
    return (Fiyat.objects.filter(tur=tur, sinif=sinif, gecerlilik__lte=tartim_ani)
            .order_by("-gecerlilik", "-id").first())


def fiyat_sirasi_kontrol(tur, sinif, fiyat, an):
    """B-22: Üst sınıfın fiyatı alt sınıftan düşük olamaz; eşit olabilir."""
    s = int(sinif)
    for k, f in bugunku_fiyatlar(tur, an).items():
        k = int(k)
        if (k < s and f.fiyat < fiyat) or (k > s and f.fiyat > fiyat):
            raise Hata("FIYAT_SIRASI", 400, "Üst sınıfın fiyatı alt sınıftan düşük olamaz.", "fiyat")


# ---------- kesinti ve hesap (B-25–B-28, B-42) ----------
def kesintiler_an(an):
    tanim = []
    for k in Kesinti.objects.order_by("id"):
        d = k.degerler.filter(gecerlilik__lte=an).order_by("-gecerlilik", "-id").first()
        if d:
            tanim.append({"ad": k.ad, "tip": k.tip, "deger": str(d.deger)})
    return tanim


def hesapla(net, birim_fiyat, tanim):
    tutar = para(Decimal(net) * Decimal(birim_fiyat))
    kalemler = []
    for k in tanim:
        d = Decimal(k["deger"])
        t = para(tutar * d / Decimal(100)) if k["tip"] == "oran" else para(d)
        kalemler.append({"ad": k["ad"], "tutar": t})
    toplam = sum((k["tutar"] for k in kalemler), SIFIR)
    return tutar, kalemler, toplam, tutar - toplam


def borc_bakiyesi(uretici):
    return Hareket.objects.filter(uretici=uretici).aggregate(s=Sum("borc_etkisi"))["s"] or SIFIR


def mahsup_hesapla(kesinti_sonrasi, borc):
    if kesinti_sonrasi < 0:  # B-28: eksiye düşmez, aşan kısım borca yazılır
        return SIFIR, SIFIR, -kesinti_sonrasi
    m = min(max(borc, SIFIR), kesinti_sonrasi)
    return m, kesinti_sonrasi - m, SIFIR


def hesap_sozluk(birim, tutar, kalemler, toplam, ks, mahsup, odenecek, borca):
    return {"birim_fiyat": para_s(birim), "teslimat_tutari": para_s(tutar),
            "kesintiler": [{"ad": k["ad"], "tutar": para_s(k["tutar"])} for k in kalemler],
            "kesinti_toplami": para_s(toplam), "kesinti_sonrasi": para_s(ks), "mahsup": para_s(mahsup),
            "odenecek": para_s(odenecek), "borca_eklenen": para_s(borca)}


def teslimat_hesabi(t):
    """Kabulden önce önizleme; kabulde kesinleşen hâli saklanır."""
    if t.hesap_kesin:
        return {k: v for k, v in t.hesap_kesin.items() if not k.startswith("_")}
    if t.sinif in (None, "ISKARTA"):
        return None
    f = tartim_fiyati(t.tur, t.sinif, t.tartim_ani)
    if not f:
        return None
    tutar, kalemler, toplam, ks = hesapla(t.net, f.fiyat, kesintiler_an(t.tartim_ani))
    m, od, borca = mahsup_hesapla(ks, borc_bakiyesi(t.uretici))
    return hesap_sozluk(f.fiyat, tutar, kalemler, toplam, ks, m, od, borca)


# ---------- kalite (B-14) ----------
def sinifla(tur, citlak, kusurlu, nem):
    for s in SINIFLAR:
        e = KaliteEsik.objects.filter(tur=tur, sinif=s).first()
        if e is None:
            raise Hata("ESIK_YOK", 409, "Kalite eşikleri tanımlanmamış.")
        if citlak >= e.citlak_en_az and kusurlu <= e.kusurlu_en_fazla and nem <= e.nem_en_fazla:
            return s
    return "ISKARTA"


# ---------- stok (B-33–B-35) ----------
def stok_durumu():
    sonuc = {"kuru": {}, "yas": {}}
    for tur in sonuc:
        for s in SINIFLAR:
            m = StokHareket.objects.filter(tur=tur, sinif=s).aggregate(t=Sum("miktar"))["t"] or Decimal("0.0")
            sonuc[tur][s] = m
    return sonuc


def stok_ekle(tur, sinif, miktar, neden, teslimat=None, satis=None):
    StokHareket.objects.create(tur=tur, sinif=sinif, miktar=miktar, neden=neden, teslimat=teslimat, satis=satis,
                               zaman=simdi())


# ---------- talepler (B-10, B-48) ----------
def acik_talep_var(nesne, nesne_id):
    return Talep.objects.filter(nesne=nesne, nesne_id=nesne_id, durum="ACIK").exists()


# ---------- fark kaydı (B-32, B-46) ----------
def alacak_olustur(uretici, tutar, aciklama, teslimat=None):
    """Eksik ödeme farkı: önce varsa borçtan düşülür (B-25 ile aynı mahsup), kalanı ödenecek fark olur."""
    tutar = para(tutar)
    an = simdi()
    Hareket.objects.create(uretici=uretici, zaman=an, tur="FARK", tutar=tutar, borc_etkisi=SIFIR, teslimat=teslimat,
                           aciklama=f"Eksik ödeme farkı: {aciklama}")
    m = min(max(borc_bakiyesi(uretici), SIFIR), tutar)
    if m > 0:
        Hareket.objects.create(uretici=uretici, zaman=an, tur="MAHSUP", tutar=m, borc_etkisi=-m, teslimat=teslimat,
                               aciklama="Fark alacağından borç mahsubu")
    kalan = tutar - m
    if kalan > 0:
        FarkAlacagi.objects.create(uretici=uretici, teslimat=teslimat, tutar=kalan, aciklama=aciklama, zaman=an)
    return m, kalan



def fark_uygula(t, kullanici, neden, yeni_net=None, yeni_fiyat=None):
    h = dict(t.hesap_kesin)
    eski_net = Decimal(h.get("_guncel_net", h["_net"]))
    eski_fiyat = Decimal(h.get("_guncel_fiyat", h["birim_fiyat"]))
    eski_ks = Decimal(h.get("_guncel_ks", h["kesinti_sonrasi"]))
    net = eski_net if yeni_net is None else yeni_net
    fiyat = eski_fiyat if yeni_fiyat is None else yeni_fiyat
    _, _, _, yeni_ks = hesapla(net, fiyat, h["_tanim"])
    fark = eski_ks - yeni_ks
    if fark > 0:  # fazla ödenmiş: borca yazılır
        Hareket.objects.create(uretici=t.uretici, zaman=simdi(), tur="FARK", tutar=fark, borc_etkisi=fark,
                               teslimat=t, aciklama=f"Fazla ödeme farkı: {neden}")
    elif fark < 0:  # eksik ödenmiş: önce borçtan düşülür, kalanı ödenir
        alacak_olustur(t.uretici, -fark, neden, t)
    if net != eski_net:
        stok_ekle(t.tur, t.sinif, net - eski_net, "duzeltme", t)
    h.update({"_guncel_net": str(net), "_guncel_fiyat": str(fiyat), "_guncel_ks": str(yeni_ks)})
    t.hesap_kesin = h
    iz(kullanici, "teslimat", t.id, "fark_kaydi", "kesinti_sonrasi", para_s(eski_ks), para_s(yeni_ks), neden)


def ayar():
    a = Ayar.objects.first()
    return a or Ayar.objects.create()


def yarim_saat():
    return timedelta(minutes=30)
