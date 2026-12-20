"""Arayüz Sözleşmesi'ndeki uç noktalar. Her uç noktanın yanında ilgili kararlar yazılıdır."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .hata import Hata, hata_cevap
from .analiz_cihazi import CihazYok, port as cihaz_portu
from .kantar import KantarYok, port
from .models import (Alici, Ayar, CihazOkuma, Denetim, FarkAlacagi, Fiyat, KantarOkuma, Hareket, KaliteEsik, Kesinti, KesintiDeger, MesaiHaftalik,
                     MesaiIstisna, Odeme, Olcum, Profil, Randevu, Satis, SINIFLAR, Talep, Teslimat, Uretici)
from .servis import (SIFIR, acik_talep_var, alacak_olustur, ayar, borc_bakiyesi, bugunku_fiyatlar, fark_uygula,
                     fiyat_sirasi_kontrol, hesap_sozluk, hesapla, iz, kesintiler_an, kg_s, mahsup_hesapla,
                     mesai_acik, mesai_araligi, metin, neden_al, ondalik, para, para_s, saat_al, simdi, sinif_al,
                     sinifla, stok_durumu, stok_ekle, tartim_fiyati, teslimat_hesabi, tur_al, yarim_saat, yerel)
from .yetki import PERSONEL, gerek, rol

GUNLER = ["pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar"]
ACIK_DURUMLAR = ("TARTILDI", "SINIFLANDIRILDI", "KABUL_EDILDI")


def surum_kontrol(nesne, veri):
    s = veri.get("surum")
    if s is None:
        raise Hata("ZORUNLU_ALAN", 400, "surum zorunludur.", "surum")
    if int(s) != nesne.surum:
        raise Hata("KAYIT_DEGISTI", 409, "Kayıt siz okuduktan sonra değişti; güncel hâline bakın.")


# =================== Kimlik ===================
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def giris(request):
    """B-58: 3 hatalı denemede hesap 5 dakika kilitlenir. Sayaç geri alınmasın diye hata istisnayla değil,
    doğrudan cevapla döner."""
    ad, sifre = request.data.get("kullanici_adi"), request.data.get("sifre")
    an = simdi()
    u = User.objects.filter(username=ad).first() if isinstance(ad, str) else None
    if u is None or not u.is_active or not hasattr(u, "profil"):
        return hata_cevap("GIRIS_HATALI", 401, "Kullanıcı adı ya da şifre yanlış.")
    p = u.profil
    if p.kilit_bitis and p.kilit_bitis > an:
        return hata_cevap("HESAP_KILITLI", 403, "Hesap kilitli; 5 dakika sonra tekrar deneyin.")
    if not isinstance(sifre, str) or not u.check_password(sifre):
        p.hatali_deneme += 1
        if p.hatali_deneme >= 3:
            p.kilit_bitis, p.hatali_deneme = an + timedelta(minutes=5), 0
            iz(None, "kullanici", u.id, "hesap_kilitlendi")
        p.save()
        return hata_cevap("GIRIS_HATALI", 401, "Kullanıcı adı ya da şifre yanlış.")
    if p.rol == "uretici" and not p.uretici.aktif:
        return hata_cevap("URETICI_PASIF", 403, "Üretici kaydı pasif.")
    p.hatali_deneme, p.kilit_bitis = 0, None
    p.save()
    token, _ = Token.objects.get_or_create(user=u)
    return Response({"token": token.key, "rol": p.rol, "sifre_degistirilmeli": p.sifre_degistirilmeli})


@api_view(["POST"])
def sifre_degistir(request):
    u = request.user
    if not u.check_password(request.data.get("eski_sifre") or ""):
        raise Hata("GECERSIZ_ALAN", 400, "Eski şifre yanlış.", "eski_sifre")
    yeni = request.data.get("yeni_sifre")
    if not isinstance(yeni, str) or len(yeni) < 8:
        raise Hata("GECERSIZ_ALAN", 400, "Yeni şifre en az 8 karakter olmalıdır.", "yeni_sifre")
    u.set_password(yeni)
    u.save()
    u.profil.sifre_degistirilmeli = False
    u.profil.save()
    iz(u, "kullanici", u.id, "sifre_degistirildi")
    return Response({"durum": "tamam"})


@api_view(["GET"])
def ben(request):
    p = request.user.profil
    d = {"kullanici_adi": request.user.username, "rol": p.rol, "sifre_degistirilmeli": p.sifre_degistirilmeli}
    if p.uretici_id:
        d["uretici"] = {"id": p.uretici_id, "uretici_no": p.uretici.uretici_no, "ad_soyad": p.uretici.ad_soyad}
    return Response(d)


# =================== Kullanıcılar (B-02) ===================
def kullanici_json(u):
    return {"id": u.id, "kullanici_adi": u.username, "rol": u.profil.rol, "aktif": u.is_active,
            "surum": u.profil.surum}


def rol_dogrula(r):
    if not isinstance(r, str) or r not in ("yonetici", "kantarci", "kalite_kontrolcu", "muhasebe"):
        raise Hata("GECERSIZ_ALAN", 400, "rol tek bir geçerli personel rolü olmalıdır.", "rol")
    return r


@api_view(["GET", "POST"])
def kullanicilar(request):
    gerek(request, "yonetici")
    if request.method == "GET":
        return Response([kullanici_json(u) for u in User.objects.filter(profil__isnull=False).order_by("id")])
    d = request.data
    ad, sifre, r = metin(d, "kullanici_adi"), metin(d, "sifre"), rol_dogrula(d.get("rol"))
    if User.objects.filter(username=ad).exists():
        raise Hata("GECERSIZ_ALAN", 400, "Bu kullanıcı adı kullanılıyor.", "kullanici_adi")
    u = User.objects.create_user(ad, password=sifre)
    Profil.objects.create(kullanici=u, rol=r)
    iz(request.user, "kullanici", u.id, "olusturuldu", "rol", None, r)
    return Response(kullanici_json(u), status=201)


@api_view(["GET", "PATCH"])
def kullanici(request, pk):
    gerek(request, "yonetici")
    u = get_object_or_404(User, pk=pk, profil__isnull=False)
    if request.method == "GET":
        return Response(kullanici_json(u))
    d = request.data
    if "rol" in d:
        rol_dogrula(d["rol"])
    surum_kontrol(u.profil, d)
    p = u.profil
    # KK-114: Kimse kendi hesabını kapatamaz ya da kendi rolünü değiştiremez. Hesapları yalnızca aktif bir yönetici
    # kapatabildiği için bu kural, sistemde her zaman en az bir aktif yönetici kalmasını da sağlar.
    if u == request.user and ((d.get("aktif") is False and u.is_active) or ("rol" in d and d["rol"] != p.rol)):
        raise Hata("KENDI_HESABI", 409, "Kendi hesabınızı kapatamaz ya da rolünüzü değiştiremezsiniz.")
    if "rol" in d and d["rol"] != p.rol:
        iz(request.user, "kullanici", u.id, "guncellendi", "rol", p.rol, d["rol"])
        p.rol = d["rol"]
    if "aktif" in d:
        if not isinstance(d["aktif"], bool):
            raise Hata("GECERSIZ_ALAN", 400, "aktif true/false olmalıdır.", "aktif")
        iz(request.user, "kullanici", u.id, "guncellendi", "aktif", u.is_active, d["aktif"])
        u.is_active = d["aktif"]
        u.save()
        if not u.is_active:
            Token.objects.filter(user=u).delete()
    p.surum += 1
    p.save()
    return Response(kullanici_json(u))


# =================== Kantar portu (B-10) ===================
@api_view(["GET", "PUT"])
def tartim_ayari(request):
    if request.method == "GET":
        gerek(request, *PERSONEL)
        return Response({"kaynak": ayar().tartim_kaynagi})
    gerek(request, "yonetici")
    k = request.data.get("kaynak")
    if k not in ("simulator", "elle"):
        raise Hata("GECERSIZ_ALAN", 400, "kaynak simulator ya da elle olmalıdır.", "kaynak")
    a = ayar()
    iz(request.user, "ayar", None, "tartim_kaynagi", "kaynak", a.tartim_kaynagi, k)
    a.tartim_kaynagi = k
    a.save()
    return Response({"kaynak": k})


def olcum_al(veri):
    o = veri.get("olcum")
    if o not in ("brut", "dara"):
        raise Hata("GECERSIZ_ALAN", 400, "olcum brut ya da dara olmalıdır.", "olcum")
    return o


def kantar_kullanilabilir():
    if ayar().tartim_kaynagi != "simulator":
        raise Hata("KANTAR_KAPALI", 409, "Tartım kaynağı elle giriş olarak ayarlı.")


@api_view(["POST"])
def kantar_basla(request):
    gerek(request, "kantarci")
    kantar_kullanilabilir()
    try:
        port().basla(olcum_al(request.data))
    except KantarYok:
        raise Hata("KANTAR_YOK", 503, "Kantara bağlanılamadı; ağırlığı elle girebilirsiniz.")
    return Response({"durum": "tartim_basladi"})


@api_view(["GET"])
def kantar_anlik(request):
    gerek(request, "kantarci")
    try:
        d, s, o = port().anlik()
    except KantarYok:
        raise Hata("KANTAR_YOK", 503, "Kantara bağlanılamadı; ağırlığı elle girebilirsiniz.")
    return Response({"deger": kg_s(d), "sabit": s, "olcum": o})


@api_view(["POST"])
def kantar_oku(request):
    """Yalnızca sabitlenmiş değer kabul edilir. Kantar aynı anda tek tartım yapar (KK-97):
    istenen ölçüm kantarda o an yapılan tartım değilse okuma reddedilir."""
    gerek(request, "kantarci")
    kantar_kullanilabilir()
    olcum = olcum_al(request.data)
    try:
        d, s, aktif = port().anlik()
    except KantarYok:
        raise Hata("KANTAR_YOK", 503, "Kantara bağlanılamadı; ağırlığı elle girebilirsiniz.")
    if aktif != olcum:
        ad = {"brut": "brüt", "dara": "dara"}
        mesaj = (f"Kantarda şu an {ad[aktif]} tartılıyor; {ad[olcum]} okunamaz." if aktif
                 else f"Önce {ad[olcum]} tartımını başlatın.")
        raise Hata("KANTAR_OLCUM_FARKLI", 409, mesaj, "olcum")
    if not s:
        raise Hata("KANTAR_SABIT_DEGIL", 409, "Kantardaki değer henüz sabitlenmedi.")
    if d <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Kantarda ağırlık yok.")
    o = KantarOkuma.objects.create(olcum=olcum, deger=Decimal(d).quantize(Decimal("0.1")), kullanici=request.user,
                                   zaman=simdi())
    return Response({"okuma_id": o.id, "olcum": olcum, "deger": kg_s(o.deger)}, status=201)


# =================== Analiz cihazı portu (B-14) ===================
@api_view(["GET", "PUT"])
def olcum_ayari(request):
    if request.method == "GET":
        gerek(request, *PERSONEL)
        return Response({"kaynak": ayar().olcum_kaynagi})
    gerek(request, "yonetici")
    k = request.data.get("kaynak")
    if k not in ("simulator", "elle"):
        raise Hata("GECERSIZ_ALAN", 400, "kaynak simulator ya da elle olmalıdır.", "kaynak")
    a = ayar()
    iz(request.user, "ayar", None, "olcum_kaynagi", "kaynak", a.olcum_kaynagi, k)
    a.olcum_kaynagi = k
    a.save()
    return Response({"kaynak": k})


def cihaz_kullanilabilir():
    if ayar().olcum_kaynagi != "simulator":
        raise Hata("CIHAZ_KAPALI", 409, "Ölçüm kaynağı elle giriş olarak ayarlı.")


def cihaz_yok():
    return Hata("CIHAZ_YOK", 503, "Analiz cihazına bağlanılamadı; ölçümü elle girebilirsiniz.")


def numune_teslimati(veri):
    t = Teslimat.objects.filter(pk=veri.get("teslimat_id")).first() if isinstance(veri.get("teslimat_id"), int) else None
    if t is None:
        raise Hata("GECERSIZ_ALAN", 400, "teslimat_id geçerli bir teslimat olmalıdır.", "teslimat_id")
    return t


def cihaz_json(d):
    return {a: f"{Decimal(d[a]).quantize(Decimal('0.1')):.1f}" for a in ("citlak", "kusurlu", "nem")}


@api_view(["POST"])
def analiz_basla(request):
    gerek(request, "kalite_kontrolcu")
    cihaz_kullanilabilir()
    t = numune_teslimati(request.data)
    try:
        cihaz_portu().basla(t.id, t.tur)
    except CihazYok:
        raise cihaz_yok()
    return Response({"durum": "analiz_basladi"})


@api_view(["GET"])
def analiz_anlik(request):
    gerek(request, "kalite_kontrolcu")
    try:
        d, hazir, numune = cihaz_portu().anlik()
    except CihazYok:
        raise cihaz_yok()
    return Response({**cihaz_json(d), "hazir": hazir, "teslimat_id": numune})


@api_view(["POST"])
def analiz_oku(request):
    """Yalnızca hazır sonuç kabul edilir. Cihaz aynı anda tek numune analiz eder:
    istenen teslimat cihazda o an analiz edilen numune değilse okuma reddedilir."""
    gerek(request, "kalite_kontrolcu")
    cihaz_kullanilabilir()
    t = numune_teslimati(request.data)
    try:
        d, hazir, numune = cihaz_portu().anlik()
    except CihazYok:
        raise cihaz_yok()
    if numune != t.id:
        mesaj = (f"Cihazda şu an #{numune} numaralı teslimatın numunesi analiz ediliyor." if numune
                 else "Önce bu teslimatın numunesi için analizi başlatın.")
        raise Hata("CIHAZ_NUMUNE_FARKLI", 409, mesaj, "teslimat_id")
    if not hazir:
        raise Hata("CIHAZ_HAZIR_DEGIL", 409, "Analiz henüz bitmedi.")
    vals = olcum_degerleri({a: f"{Decimal(d[a]).quantize(Decimal('0.1')):.1f}" for a in d})
    o = CihazOkuma.objects.create(teslimat=t, kullanici=request.user, zaman=simdi(), **vals)
    return Response({"okuma_id": o.id, "teslimat_id": t.id, **cihaz_json(vals)}, status=201)


# =================== Ayarlar ===================
def mesai_kaydi(nesne, v, alan):
    if not isinstance(v, dict):
        raise Hata("GECERSIZ_ALAN", 400, f"{alan} geçersiz.", alan)
    if v.get("kapali") is True:
        nesne.kapali, nesne.acilis, nesne.kapanis = True, None, None
    else:
        a, k = saat_al(v.get("acilis", ""), "acilis"), saat_al(v.get("kapanis", ""), "kapanis")
        if a >= k:
            raise Hata("GECERSIZ_ALAN", 400, "Açılış kapanıştan önce olmalıdır.", alan)
        nesne.kapali, nesne.acilis, nesne.kapanis = False, a, k
    nesne.save()


@api_view(["GET", "PUT"])
def mesai_haftalik(request):
    gerek(request, *(PERSONEL + ("uretici",)) if request.method == "GET" else ("yonetici",))
    if request.method == "GET":
        out = {}
        for i, g in enumerate(GUNLER):
            m = MesaiHaftalik.objects.filter(gun=i).first()
            out[g] = ({"kapali": True} if not m or m.kapali else
                      {"acilis": m.acilis.strftime("%H:%M"), "kapanis": m.kapanis.strftime("%H:%M")})
        return Response(out)
    for i, g in enumerate(GUNLER):
        if g in request.data:
            m, _ = MesaiHaftalik.objects.get_or_create(gun=i)
            mesai_kaydi(m, request.data[g], g)
    iz(request.user, "ayar", None, "mesai_haftalik", "mesai", None, request.data)
    return Response({"durum": "tamam"})


@api_view(["GET", "PUT"])
def mesai_istisna(request, tarih):
    gerek(request, *(PERSONEL + ("uretici",)) if request.method == "GET" else ("yonetici",))
    t = parse_date(tarih)
    if not t:
        raise Hata("GECERSIZ_ALAN", 400, "Tarih YYYY-AA-GG olmalıdır.", "tarih")
    if request.method == "GET":  # o günün geçerli mal kabul saatleri: önce tek gün istisnası, yoksa haftalık (B-57)
        kaynak = "istisna" if MesaiIstisna.objects.filter(tarih=t).exists() else "haftalik"
        a = mesai_araligi(t)
        out = {"tarih": t.isoformat(), "kaynak": kaynak}
        out.update({"kapali": True} if not a else {"acilis": a[0].strftime("%H:%M"), "kapanis": a[1].strftime("%H:%M")})
        return Response(out)
    m, _ = MesaiIstisna.objects.get_or_create(tarih=t)
    mesai_kaydi(m, request.data, "istisna")
    iz(request.user, "ayar", None, "mesai_istisna", tarih, None, request.data)
    return Response({"durum": "tamam"})


@api_view(["GET", "PUT"])
def randevu_ayari(request):
    gerek(request, "yonetici")
    if request.method == "GET":
        return Response({"dilim_kapasitesi": ayar().dilim_kapasitesi})
    k = request.data.get("dilim_kapasitesi")
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise Hata("GECERSIZ_ALAN", 400, "dilim_kapasitesi pozitif tamsayı olmalıdır.", "dilim_kapasitesi")
    a = ayar()
    iz(request.user, "ayar", None, "randevu_ayari", "dilim_kapasitesi", a.dilim_kapasitesi, k)
    a.dilim_kapasitesi = k
    a.save()
    return Response({"dilim_kapasitesi": k})


@api_view(["GET", "PUT"])
def kalite_esikleri(request):
    gerek(request, "yonetici")
    if request.method == "GET":
        out = {"kuru": {}, "yas": {}}
        for e in KaliteEsik.objects.all():
            out[e.tur][e.sinif] = {"citlak_en_az": str(e.citlak_en_az), "kusurlu_en_fazla": str(e.kusurlu_en_fazla),
                                   "nem_en_fazla": str(e.nem_en_fazla)}
        return Response(out)
    for tur, siniflar in request.data.items():
        if tur not in ("kuru", "yas") or not isinstance(siniflar, dict):
            raise Hata("GECERSIZ_ALAN", 400, "Eşik tablosu geçersiz.", tur)
        for s, e in siniflar.items():
            if s not in SINIFLAR or not isinstance(e, dict):
                raise Hata("GECERSIZ_ALAN", 400, "Eşik tablosu geçersiz.", s)
            vals = {a: ondalik(e.get(a), a, 2) for a in ("citlak_en_az", "kusurlu_en_fazla", "nem_en_fazla")}
            if any(v < 0 or v > 100 for v in vals.values()):
                raise Hata("GECERSIZ_ALAN", 400, "Oranlar 0–100 arasında olmalıdır.")
            KaliteEsik.objects.update_or_create(tur=tur, sinif=s, defaults=vals)
    iz(request.user, "ayar", None, "kalite_esikleri", "esikler", None, request.data)
    return Response({"durum": "tamam"})


# =================== Fiyat (B-19–B-23) ===================
def fiyat_json(f):
    return {"id": f.id, "tur": f.tur, "sinif": f.sinif, "fiyat": para_s(f.fiyat),
            "gecerlilik": yerel(f.gecerlilik).isoformat()}


def fiyat_degeri(veri):
    f = ondalik(veri.get("fiyat"), "fiyat", 2)
    if f <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Fiyat sıfırdan büyük olmalıdır.", "fiyat")
    return f


@api_view(["POST"])
def fiyatlar(request):
    gerek(request, "yonetici")
    d, an = request.data, simdi()
    tur, sinif, f = tur_al(d), sinif_al(d), fiyat_degeri(d)
    if d.get("gecerlilik") is not None:
        g = parse_datetime(str(d["gecerlilik"]))
        if g and g > an:
            raise Hata("ILERI_TARIH", 400, "Fiyat yalnızca o an için girilebilir.", "gecerlilik")
        raise Hata("GECERSIZ_ALAN", 400, "gecerlilik gönderilemez.", "gecerlilik")
    fiyat_sirasi_kontrol(tur, sinif, f, an)
    kayit = Fiyat.objects.create(tur=tur, sinif=sinif, fiyat=f, gecerlilik=an, girilen_gun=yerel(an).date())
    iz(request.user, "fiyat", kayit.id, "girildi", "fiyat", None, para_s(f))
    return Response(fiyat_json(kayit), status=201)


@api_view(["GET"])
def fiyatlar_bugun(request):
    an = simdi()
    return Response({tur: {s: {"id": f.id, "fiyat": para_s(f.fiyat)} for s, f in bugunku_fiyatlar(tur, an).items()}
                     for tur in ("kuru", "yas")})


@api_view(["POST"])
def fiyat_duzelt(request, pk):
    gerek(request, "yonetici")
    kayit = get_object_or_404(Fiyat, pk=pk)
    neden = neden_al(request.data)
    f = fiyat_degeri(request.data)
    fiyat_sirasi_kontrol(kayit.tur, kayit.sinif, f, simdi())
    iz(request.user, "fiyat", kayit.id, "duzeltildi", "fiyat", para_s(kayit.fiyat), para_s(f), neden)
    kayit.fiyat = f
    kayit.save()
    return Response(fiyat_json(kayit))


# =================== Kesintiler (B-27) ===================
def kesinti_degeri(tip, v):
    d = ondalik(v, "deger", 2)
    if d < 0 or (tip == "oran" and d > 100):
        raise Hata("GECERSIZ_ALAN", 400, "Kesinti değeri geçersiz.", "deger")
    return d


def kesinti_json(k):
    son = k.degerler.order_by("-gecerlilik", "-id").first()
    return {"id": k.id, "ad": k.ad, "tip": k.tip, "deger": str(son.deger) if son else None, "surum": k.surum}


@api_view(["GET", "POST"])
def kesintiler(request):
    gerek(request, "yonetici")
    if request.method == "GET":
        return Response([kesinti_json(k) for k in Kesinti.objects.order_by("id")])
    d = request.data
    ad, tip = metin(d, "ad"), d.get("tip")
    if tip not in ("oran", "sabit"):
        raise Hata("GECERSIZ_ALAN", 400, "tip oran ya da sabit olmalıdır.", "tip")
    deger = kesinti_degeri(tip, d.get("deger"))
    k = Kesinti.objects.create(ad=ad, tip=tip)
    KesintiDeger.objects.create(kesinti=k, deger=deger, gecerlilik=simdi())
    iz(request.user, "kesinti", k.id, "olusturuldu", "deger", None, deger)
    return Response(kesinti_json(k), status=201)


@api_view(["PATCH"])
def kesinti(request, pk):
    gerek(request, "yonetici")
    k = get_object_or_404(Kesinti, pk=pk)
    deger = kesinti_degeri(k.tip, request.data.get("deger"))
    eski = kesinti_json(k)["deger"]
    KesintiDeger.objects.create(kesinti=k, deger=deger, gecerlilik=simdi())
    k.surum += 1
    k.save()
    iz(request.user, "kesinti", k.id, "guncellendi", "deger", eski, deger)
    return Response(kesinti_json(k))


# =================== Üreticiler (B-05–B-08, B-43, B-55, B-56) ===================
def kendi_uretici(request, u):
    return rol(request) == "uretici" and request.user.profil.uretici_id == u.id


def uretici_json(u, request):
    r, kendisi = rol(request), kendi_uretici(request, u)
    d = {"id": u.id, "uretici_no": u.uretici_no, "ad_soyad": u.ad_soyad, "telefon": u.telefon,
         "koy_adres": u.koy_adres, "aktif": u.aktif, "surum": u.surum}
    if kendisi or r in ("kantarci", "muhasebe", "yonetici"):
        d["tc_kimlik_no"] = u.tc_kimlik_no
    if kendisi or r in ("muhasebe", "yonetici"):
        d["iban"] = u.iban
    return d


@api_view(["GET", "POST"])
def ureticiler(request):
    if request.method == "GET":  # arama: TC, üretici no ya da ad (en fazla 20 sonuç)
        gerek(request, "kantarci", "muhasebe", "yonetici")
        ara = (request.GET.get("ara") or "").strip()
        q = Uretici.objects.order_by("ad_soyad", "id")
        if ara:
            from django.db.models import Q
            q = q.filter(Q(tc_kimlik_no=ara) | Q(uretici_no__iexact=ara) | Q(ad_soyad__icontains=ara))
        return Response([uretici_json(u, request) for u in q[:20]])
    gerek(request, "kantarci", "yonetici")
    d = request.data
    ad, tc, tel = metin(d, "ad_soyad"), metin(d, "tc_kimlik_no"), metin(d, "telefon")
    if not (len(tc) == 11 and tc.isdigit()):
        raise Hata("GECERSIZ_ALAN", 400, "TC kimlik no 11 haneli olmalıdır.", "tc_kimlik_no")
    if d.get("kvkk_aydinlatma") is not True:
        raise Hata("KVKK_ONAYI_YOK", 400, "KVKK aydınlatması yapıldı kutusu işaretlenmelidir.", "kvkk_aydinlatma")
    if Uretici.objects.filter(tc_kimlik_no=tc).exists():
        raise Hata("TC_KAYITLI", 409, "Bu TC kimlik no ile kayıtlı üretici var.", "tc_kimlik_no")
    u = Uretici.objects.create(ad_soyad=ad, tc_kimlik_no=tc, telefon=tel, koy_adres=metin(d, "koy_adres", False),
                               kvkk_aydinlatma=True, olusturma=simdi())
    u.uretici_no = f"U-{u.id:05d}"
    u.save()
    iz(request.user, "uretici", u.id, "olusturuldu", "kvkk_aydinlatma", None, True)
    return Response(uretici_json(u, request), status=201)


@api_view(["GET", "PATCH"])
def uretici(request, pk):
    u = get_object_or_404(Uretici, pk=pk)
    if request.method == "GET":
        if not (rol(request) in PERSONEL or kendi_uretici(request, u)):
            raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
        return Response(uretici_json(u, request))
    gerek(request, "kantarci", "yonetici")
    d = request.data
    if "tc_kimlik_no" in d or "iban" in d:
        raise Hata("GECERSIZ_ALAN", 400, "Bu alan bu işlemle değiştirilemez.")
    surum_kontrol(u, d)
    for alan in ("ad_soyad", "telefon", "koy_adres"):
        if alan in d:
            yeni = metin(d, alan, alan != "koy_adres")
            iz(request.user, "uretici", u.id, "guncellendi", alan, getattr(u, alan), yeni)
            setattr(u, alan, yeni)
    u.surum += 1
    u.save()
    return Response(uretici_json(u, request))


@api_view(["PUT"])
def uretici_iban(request, pk):
    gerek(request, "muhasebe")
    u = get_object_or_404(Uretici, pk=pk)
    iban = metin(request.data, "iban").replace(" ", "").upper()
    if not (iban.startswith("TR") and len(iban) == 26 and iban[2:].isdigit()):
        raise Hata("GECERSIZ_ALAN", 400, "IBAN TR ile başlayan 26 karakter olmalıdır.", "iban")
    iz(request.user, "uretici", u.id, "guncellendi", "iban", u.iban or None, iban)
    u.iban = iban
    u.surum += 1
    u.save()
    return Response(uretici_json(u, request))


@api_view(["POST"])
def uretici_pasiflestir(request, pk):
    gerek(request, "yonetici")
    u = get_object_or_404(Uretici, pk=pk)
    if u.teslimatlar.filter(durum__in=ACIK_DURUMLAR).exists():
        raise Hata("ACIK_TESLIMAT_VAR", 409, "Üreticinin açık teslimatı var.")
    u.aktif = False
    u.surum += 1
    u.save()
    # Pasif üreticinin açık oturumu da hemen düşer (KK-115).
    Token.objects.filter(user__profil__uretici=u).delete()
    iz(request.user, "uretici", u.id, "pasiflestirildi", "aktif", True, False)
    return Response(uretici_json(u, request))


@api_view(["POST"])
def uretici_aktiflestir(request, pk):
    gerek(request, "yonetici")
    u = get_object_or_404(Uretici, pk=pk)
    u.aktif = True
    u.surum += 1
    u.save()
    iz(request.user, "uretici", u.id, "aktiflestirildi", "aktif", False, True)
    return Response(uretici_json(u, request))


def gecici_sifre_al(veri):
    s = veri.get("gecici_sifre")
    if not isinstance(s, str) or len(s) < 8:
        raise Hata("GECERSIZ_ALAN", 400, "Geçici şifre en az 8 karakter olmalıdır.", "gecici_sifre")
    return s


@api_view(["POST"])
def uretici_hesap(request, pk):
    gerek(request, "kantarci")
    u = get_object_or_404(Uretici, pk=pk)
    if Profil.objects.filter(uretici=u).exists():
        raise Hata("GECERSIZ_ALAN", 400, "Üreticinin zaten hesabı var.")
    k = User.objects.create_user(u.uretici_no, password=gecici_sifre_al(request.data))
    Profil.objects.create(kullanici=k, rol="uretici", uretici=u, sifre_degistirilmeli=True)
    iz(request.user, "uretici", u.id, "hesap_acildi", "kullanici_adi", None, u.uretici_no)
    return Response({"kullanici_adi": u.uretici_no}, status=201)


@api_view(["POST"])
def uretici_gecici_sifre(request, pk):
    gerek(request, "kantarci", "yonetici")
    u = get_object_or_404(Uretici, pk=pk)
    p = Profil.objects.filter(uretici=u).first()
    if p is None:
        raise Hata("BULUNAMADI", 404, "Üreticinin hesabı yok.")
    p.kullanici.set_password(gecici_sifre_al(request.data))
    p.kullanici.save()
    p.sifre_degistirilmeli, p.hatali_deneme, p.kilit_bitis = True, 0, None
    p.save()
    iz(request.user, "uretici", u.id, "sifre_sifirlama", "sifre_sifirlama")
    return Response({"durum": "tamam"})


@api_view(["POST"])
def uretici_avans(request, pk):
    gerek(request, "muhasebe")
    u = get_object_or_404(Uretici, pk=pk)
    tutar = ondalik(request.data.get("tutar"), "tutar", 2)
    if tutar <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Tutar sıfırdan büyük olmalıdır.", "tutar")
    if not u.aktif:
        raise Hata("URETICI_PASIF", 409, "Üretici pasif.")
    Hareket.objects.create(uretici=u, zaman=simdi(), tur="AVANS", tutar=tutar, borc_etkisi=tutar, aciklama="Avans")
    iz(request.user, "uretici", u.id, "avans", "tutar", None, para_s(tutar))
    return Response({"borc_bakiyesi": para_s(borc_bakiyesi(u))}, status=201)


@api_view(["GET"])
def uretici_ekstre(request, pk):
    u = get_object_or_404(Uretici, pk=pk)
    if not (rol(request) in ("muhasebe", "yonetici") or kendi_uretici(request, u)):
        raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
    q = u.hareketler.order_by("zaman", "id")
    b, s = parse_date(request.GET.get("baslangic") or ""), parse_date(request.GET.get("bitis") or "")
    hareketler = [h for h in q if (not b or yerel(h.zaman).date() >= b) and (not s or yerel(h.zaman).date() <= s)]
    return Response({"uretici": {"id": u.id, "uretici_no": u.uretici_no, "ad_soyad": u.ad_soyad},
                     "borc_bakiyesi": para_s(borc_bakiyesi(u)),
                     "hareketler": [{"zaman": yerel(h.zaman).isoformat(), "tur": h.tur, "tutar": para_s(h.tutar),
                                     "borc_etkisi": para_s(h.borc_etkisi), "teslimat_id": h.teslimat_id,
                                     "aciklama": h.aciklama} for h in hareketler]})


# =================== Teslimatlar (B-09–B-19, B-25, B-34) ===================
def teslimat_json(t, request):
    r = rol(request)
    ur = {"id": t.uretici_id, "uretici_no": t.uretici.uretici_no, "ad_soyad": t.uretici.ad_soyad}
    if r in ("kantarci", "muhasebe", "yonetici"):
        ur["tc_kimlik_no"] = t.uretici.tc_kimlik_no
    return {"id": t.id, "surum": t.surum, "uretici": ur, "tur": t.tur, "brut_kg": kg_s(t.brut),
            "dara_kg": kg_s(t.dara), "net_kg": kg_s(t.net), "tartim_ani": yerel(t.tartim_ani).isoformat(),
            "getiren_kendisi": t.getiren_kendisi, "getiren_ad": t.getiren_ad, "brut_kaynak": t.brut_kaynak,
            "dara_kaynak": t.dara_kaynak, "elle_girildi": "elle" in (t.brut_kaynak, t.dara_kaynak),
            "durum": t.durum, "sinif": t.sinif,
            "olcumler": [{"citlak": str(o.citlak), "kusurlu": str(o.kusurlu), "nem": str(o.nem),
                          "zaman": yerel(o.zaman).isoformat(), "gecerli": o.gecerli, "kaynak": o.kaynak}
                         for o in t.olcumler.order_by("id")],
            "olcum_elle": any(o.kaynak == "elle" for o in t.olcumler.filter(gecerli=True)),
            "itiraz_yapildi": t.itiraz_yapildi, "itiraz_acik": t.itiraz_acik, "iptal_nedeni": t.iptal_nedeni,
            "hesap": teslimat_hesabi(t)}


def agirlik(veri, alan):
    return ondalik(veri.get(alan), alan, 1, "ONDALIK_FAZLA")


def agirlik_dogrula(brut, dara):
    if brut <= 0 or dara < 0:
        raise Hata("GECERSIZ_ALAN", 400, "Brüt sıfırdan büyük, dara sıfır ya da pozitif olmalıdır.")
    if dara >= brut:
        raise Hata("DARA_GECERSIZ", 400, "Dara brütten küçük olmalıdır.", "dara_kg")


@api_view(["GET", "POST"])
def teslimatlar(request):
    if request.method == "GET":  # liste: durum (virgülle birden çok), tarih (YYYY-AA-GG), uretici_id
        gerek(request, *PERSONEL)
        q = Teslimat.objects.select_related("uretici").order_by("-tartim_ani", "-id")
        if request.GET.get("durum"):
            q = q.filter(durum__in=request.GET["durum"].split(","))
        if request.GET.get("uretici_id"):
            q = q.filter(uretici_id=request.GET["uretici_id"])
        t = parse_date(request.GET.get("tarih") or "")
        return Response([teslimat_json(x, request) for x in q[:200] if not t or yerel(x.tartim_ani).date() == t])
    gerek(request, "kantarci")
    d, an = request.data, simdi()
    if "tartim_ani" in d:
        raise Hata("GECERSIZ_ALAN", 400, "Tartım anı elle girilemez.", "tartim_ani")
    if d.get("uretici_id") is None:
        raise Hata("ZORUNLU_ALAN", 400, "uretici_id zorunludur.", "uretici_id")
    u = Uretici.objects.filter(pk=d.get("uretici_id")).first()
    if u is None:
        raise Hata("URETICI_YOK", 404, "Kayıtlı üretici yok; önce üretici kaydı açın.", "uretici_id")
    tur = tur_al(d)
    okumalar = []

    def kaynak(olcum):  # B-10: kantar okuması ya da elle giriş
        oid = d.get(f"{olcum}_okuma_id")
        if oid is not None:
            o = KantarOkuma.objects.filter(pk=oid, olcum=olcum, teslimat__isnull=True, kullanici=request.user).first()
            if o is None:
                raise Hata("OKUMA_GECERSIZ", 409, "Kantar okuması geçersiz ya da daha önce kullanılmış.", f"{olcum}_okuma_id")
            okumalar.append(o)
            return o.deger, "kantar"
        return agirlik(d, f"{olcum}_kg"), "elle"

    (brut, brut_kaynak), (dara, dara_kaynak) = kaynak("brut"), kaynak("dara")
    agirlik_dogrula(brut, dara)
    kendisi = d.get("getiren_kendisi")
    if not isinstance(kendisi, bool):
        raise Hata("ZORUNLU_ALAN", 400, "getiren_kendisi zorunludur.", "getiren_kendisi")
    getiren = "" if kendisi else metin(d, "getiren_ad")
    if not u.aktif:
        raise Hata("URETICI_PASIF", 409, "Üretici pasif.")
    if not mesai_acik(an):
        raise Hata("MESAI_DISI", 409, "Mal kabul saati dışında.")
    if len(bugunku_fiyatlar(tur, an)) < 3:
        raise Hata("FIYAT_YOK", 409, "Bugünün fiyatı girilmedi.")
    if brut_kaynak == "elle" and ayar().tartim_kaynagi == "simulator" and port().erisilebilir():
        raise Hata("KANTAR_KULLANILMALI", 409, "Kantar çalışıyor; brüt ağırlık kantardan okunmalıdır.", "brut_kg")
    t = Teslimat.objects.create(uretici=u, tur=tur, brut=brut, dara=dara, tartim_ani=an, getiren_kendisi=kendisi,
                                getiren_ad=getiren, brut_kaynak=brut_kaynak, dara_kaynak=dara_kaynak)
    for o in okumalar:
        o.teslimat = t
        o.save()
    if "elle" in (brut_kaynak, dara_kaynak):
        iz(request.user, "teslimat", t.id, "elle_girildi", "kaynak", None, f"brüt {brut_kaynak}, dara {dara_kaynak}")
    r = Randevu.objects.filter(uretici=u, durum="ALINDI", baslangic__lte=an, bitis__gt=an).first()
    if r:
        r.durum = "GELDI"
        r.save()
    iz(request.user, "teslimat", t.id, "acildi", "net_kg", None, kg_s(t.net))
    return Response(teslimat_json(t, request), status=201)


@api_view(["GET"])
def teslimat(request, pk):
    gerek(request, *PERSONEL)
    return Response(teslimat_json(get_object_or_404(Teslimat, pk=pk), request))


def olcum_degerleri(veri):
    vals = {}
    for a in ("citlak", "kusurlu", "nem"):
        v = ondalik(veri.get(a), a, 2)
        if v < 0 or v > 100:
            raise Hata("GECERSIZ_ALAN", 400, "Oranlar 0 ile 100 arasında olmalıdır.", a)
        vals[a] = v
    return vals


def olcum_ekle(t, vals, kullanici, kaynak):
    t.olcumler.filter(gecerli=True).update(gecerli=False)
    o = Olcum.objects.create(teslimat=t, zaman=simdi(), gecerli=True, kaynak=kaynak, **vals)
    t.sinif = sinifla(t.tur, vals["citlak"], vals["kusurlu"], vals["nem"])
    iz(kullanici, "teslimat", t.id, "olcum", "sinif", None, t.sinif)
    return o


@api_view(["POST"])
def teslimat_olcum(request, pk):
    gerek(request, "kalite_kontrolcu")
    t = get_object_or_404(Teslimat, pk=pk)
    oid = request.data.get("okuma_id")
    okuma = None
    if oid is not None:  # B-14: analiz cihazı okuması ya da elle giriş
        okuma = CihazOkuma.objects.filter(pk=oid, teslimat=t, olcum__isnull=True, kullanici=request.user).first()
        if okuma is None:
            raise Hata("OKUMA_GECERSIZ", 409, "Cihaz okuması geçersiz, başka teslimata ait ya da daha önce kullanılmış.",
                       "okuma_id")
        vals = {"citlak": okuma.citlak, "kusurlu": okuma.kusurlu, "nem": okuma.nem}
    else:
        vals = olcum_degerleri(request.data)
    if not (t.durum == "TARTILDI" or (t.durum == "SINIFLANDIRILDI" and t.itiraz_acik)):
        raise Hata("DURUM_GECERSIZ", 409, "Ölçüm bu aşamada girilemez; düzeltme talebi açın.")
    if acik_talep_var("teslimat", t.id):
        raise Hata("ACIK_TALEP", 409, "Teslimatta açık bir düzeltme talebi var.")
    if okuma is None and ayar().olcum_kaynagi == "simulator" and cihaz_portu().erisilebilir():
        raise Hata("CIHAZ_KULLANILMALI", 409, "Analiz cihazı çalışıyor; ölçüm cihazdan okunmalıdır.")
    ikinci = t.itiraz_acik
    o = olcum_ekle(t, vals, request.user, "cihaz" if okuma else "elle")
    if okuma:
        okuma.olcum = o
        okuma.save()
    else:
        iz(request.user, "teslimat", t.id, "elle_girildi", "olcum_kaynagi", None, "elle")
    t.durum, t.itiraz_acik = "SINIFLANDIRILDI", False
    if ikinci and t.sinif == "ISKARTA":  # B-17: ikinci ıskartada otomatik iptal
        t.durum, t.iptal_nedeni = "IPTAL", "ıskarta"
        iz(None, "teslimat", t.id, "iptal", "durum", "SINIFLANDIRILDI", "IPTAL", "ıskarta")
    t.surum += 1
    t.save()
    return Response({"durum": t.durum, "sinif": t.sinif})


@api_view(["POST"])
def teslimat_itiraz(request, pk):
    gerek(request, "kantarci")
    t = get_object_or_404(Teslimat, pk=pk)
    if t.durum != "SINIFLANDIRILDI":
        raise Hata("DURUM_GECERSIZ", 409, "İtiraz yalnızca sınıflandırılmış teslimata yapılır.")
    if t.itiraz_yapildi:
        raise Hata("ITIRAZ_YAPILDI", 409, "İtiraz hakkı kullanılmış.")
    t.itiraz_yapildi = t.itiraz_acik = True
    t.surum += 1
    t.save()
    iz(request.user, "teslimat", t.id, "itiraz")
    return Response({"durum": t.durum, "itiraz_acik": True})


@api_view(["POST"])
def teslimat_kabul(request, pk):
    gerek(request, "kantarci")
    t = get_object_or_404(Teslimat, pk=pk)
    if t.durum != "SINIFLANDIRILDI":
        raise Hata("DURUM_GECERSIZ", 409, "Yalnızca sınıflandırılmış teslimat kabul edilebilir.")
    if acik_talep_var("teslimat", t.id):
        raise Hata("ACIK_TALEP", 409, "Teslimatta açık bir düzeltme talebi var.")
    if t.itiraz_acik:
        raise Hata("ITIRAZ_ACIK", 409, "İtiraz yapıldı; yeni ölçüm bekleniyor.")
    if t.sinif == "ISKARTA":
        raise Hata("ISKARTA_KABUL_EDILEMEZ", 409, "Iskarta teslimat kabul edilemez.")
    f = tartim_fiyati(t.tur, t.sinif, t.tartim_ani)
    tanim = kesintiler_an(t.tartim_ani)
    tutar, kalemler, toplam, ks = hesapla(t.net, f.fiyat, tanim)
    m, od, borca = mahsup_hesapla(ks, borc_bakiyesi(t.uretici))  # B-25: kabul anında mahsup
    an, u = simdi(), t.uretici
    Hareket.objects.create(uretici=u, zaman=an, tur="TESLIMAT", tutar=para(ks), borc_etkisi=SIFIR, teslimat=t,
                           aciklama=f"Teslimat #{t.id}")
    if m > 0:
        Hareket.objects.create(uretici=u, zaman=an, tur="MAHSUP", tutar=m, borc_etkisi=-m, teslimat=t,
                               aciklama="Borç mahsubu")
    if borca > 0:
        Hareket.objects.create(uretici=u, zaman=an, tur="KESINTI_ASIMI", tutar=borca, borc_etkisi=borca, teslimat=t,
                               aciklama="Kesintiler tutarı aştı")
    h = hesap_sozluk(f.fiyat, tutar, kalemler, toplam, ks, m, od, borca)
    h.update({"_net": str(t.net), "_tanim": tanim})
    t.hesap_kesin, t.durum, t.kabul_zamani = h, "KABUL_EDILDI", an
    t.surum += 1
    t.save()
    stok_ekle(t.tur, t.sinif, t.net, "kabul", t)
    iz(request.user, "teslimat", t.id, "kabul", "durum", "SINIFLANDIRILDI", "KABUL_EDILDI")
    return Response({"durum": t.durum, "hesap": teslimat_hesabi(t)})


@api_view(["POST"])
def teslimat_iptal(request, pk):
    gerek(request, "kantarci")
    t = get_object_or_404(Teslimat, pk=pk)
    neden = neden_al(request.data)
    if t.durum not in ("TARTILDI", "SINIFLANDIRILDI"):
        raise Hata("DURUM_GECERSIZ", 409, "Kabul edilmiş teslimat iptal edilemez.")
    eski = t.durum
    t.durum, t.iptal_nedeni = "IPTAL", neden
    t.surum += 1
    t.save()
    iz(request.user, "teslimat", t.id, "iptal", "durum", eski, "IPTAL", neden)
    return Response({"durum": t.durum})


TALEP_ROLLERI = {"brut_kg": "kantarci", "dara_kg": "kantarci", "uretici_id": "kantarci",
                 "olcum": "kalite_kontrolcu", "birim_fiyat": "muhasebe"}


def talep_json(t):
    return {"id": t.id, "nesne": t.nesne, "nesne_id": t.nesne_id, "alan": t.alan, "eski_deger": t.eski_deger,
            "yeni_deger": t.yeni_deger, "neden": t.neden, "durum": t.durum, "red_nedeni": t.red_nedeni,
            "acan": t.acan.username, "zaman": yerel(t.zaman).isoformat()}


@api_view(["POST"])
def teslimat_duzeltme_talebi(request, pk):
    d = request.data
    alan = d.get("alan")
    if alan not in TALEP_ROLLERI:
        raise Hata("GECERSIZ_ALAN", 400, "Bu alan için düzeltme talebi açılamaz.", "alan")
    gerek(request, TALEP_ROLLERI[alan])
    t = get_object_or_404(Teslimat, pk=pk)
    neden = neden_al(d)
    if t.durum == "IPTAL":
        raise Hata("DURUM_GECERSIZ", 409, "İptal edilmiş teslimat düzeltilemez.")
    if acik_talep_var("teslimat", t.id):
        raise Hata("ACIK_TALEP", 409, "Bu kayıtta zaten açık bir talep var.")
    kesin = t.durum in ("KABUL_EDILDI", "ODENDI")
    if alan in ("brut_kg", "dara_kg"):
        yeni = kg_s(agirlik(d, "yeni_deger"))
        eski = kg_s(t.brut if alan == "brut_kg" else t.dara)
    elif alan == "uretici_id":
        if not Uretici.objects.filter(pk=d.get("yeni_deger")).exists():
            raise Hata("URETICI_YOK", 404, "Üretici yok.", "yeni_deger")
        yeni, eski = int(d["yeni_deger"]), t.uretici_id
    elif alan == "olcum":
        if not t.olcumler.exists():
            raise Hata("DURUM_GECERSIZ", 409, "Henüz ölçüm yok.")
        if not isinstance(d.get("yeni_deger"), dict):
            raise Hata("GECERSIZ_ALAN", 400, "yeni_deger ölçüm nesnesi olmalıdır.", "yeni_deger")
        yeni = {k: str(v) for k, v in olcum_degerleri(d["yeni_deger"]).items()}
        o = t.olcumler.filter(gecerli=True).last()
        eski = {"citlak": str(o.citlak), "kusurlu": str(o.kusurlu), "nem": str(o.nem)} if o else None
    else:  # birim_fiyat
        if not kesin:
            raise Hata("DURUM_GECERSIZ", 409, "Kabul edilmemiş teslimatta fiyat, fiyat tablosundan düzeltilir.")
        yeni = para_s(fiyat_degeri({"fiyat": d.get("yeni_deger")}))
        eski = t.hesap_kesin.get("_guncel_fiyat", t.hesap_kesin["birim_fiyat"])
    talep = Talep.objects.create(nesne="teslimat", nesne_id=t.id, alan=alan, eski_deger=eski, yeni_deger=yeni,
                                 neden=neden, acan=request.user, zaman=simdi())
    iz(request.user, "talep", talep.id, "acildi", alan, eski, yeni, neden)
    return Response(talep_json(talep), status=201)


# =================== Talepler (B-10, B-32, B-46) ===================
@api_view(["GET"])
def talepler(request):
    gerek(request, *PERSONEL)
    q = Talep.objects.order_by("id")
    if request.GET.get("durum"):
        q = q.filter(durum=request.GET["durum"])
    return Response([talep_json(t) for t in q[:200]])


@api_view(["GET"])
def talep(request, pk):
    gerek(request, *PERSONEL)
    return Response(talep_json(get_object_or_404(Talep, pk=pk)))


def teslimat_talebini_uygula(talep, kullanici):
    t = Teslimat.objects.get(pk=talep.nesne_id)
    kesin = t.durum in ("KABUL_EDILDI", "ODENDI")
    a, yeni = talep.alan, talep.yeni_deger
    if a in ("brut_kg", "dara_kg"):
        brut = Decimal(yeni) if a == "brut_kg" else t.brut
        dara = Decimal(yeni) if a == "dara_kg" else t.dara
        agirlik_dogrula(brut, dara)
        if kesin:
            fark_uygula(t, kullanici, talep.neden, yeni_net=brut - dara)
        else:
            iz(kullanici, "teslimat", t.id, "duzeltildi", a, kg_s(getattr(t, a[:4])), kg_s(Decimal(yeni)),
               talep.neden)
            t.brut, t.dara = brut, dara
    elif a == "uretici_id":
        yeni_u = Uretici.objects.get(pk=yeni)
        if not yeni_u.aktif:
            raise Hata("URETICI_PASIF", 409, "Aktarılacak üretici pasif.")
        if kesin:  # B-46: kabulden sonra fark kayıtlarıyla
            ks = Decimal(t.hesap_kesin.get("_guncel_ks", t.hesap_kesin["kesinti_sonrasi"]))
            an = simdi()
            Hareket.objects.create(uretici=t.uretici, zaman=an, tur="FARK", tutar=ks, borc_etkisi=ks, teslimat=t,
                                   aciklama=f"Yanlış üreticiye kayıt: {talep.neden}")
            alacak_olustur(yeni_u, ks, f"Yanlış üreticiye kayıt düzeltmesi: {talep.neden}", t)
            iz(kullanici, "teslimat", t.id, "fark_kaydi", "uretici_id", t.uretici_id, yeni_u.id, talep.neden)
        else:
            iz(kullanici, "teslimat", t.id, "duzeltildi", "uretici_id", t.uretici_id, yeni_u.id, talep.neden)
            t.uretici = yeni_u
    elif a == "olcum":
        vals = {k: Decimal(v) for k, v in yeni.items()}
        if kesin:
            yeni_sinif = sinifla(t.tur, vals["citlak"], vals["kusurlu"], vals["nem"])
            if yeni_sinif == "ISKARTA":
                raise Hata("ISKARTA_KABUL_EDILEMEZ", 409, "Kabul edilmiş teslimat ıskartaya çevrilemez.")
            f = tartim_fiyati(t.tur, yeni_sinif, t.tartim_ani)
            fark_uygula(t, kullanici, talep.neden, yeni_fiyat=f.fiyat)
        else:
            olcum_ekle(t, vals, kullanici, "duzeltme")
    elif a == "birim_fiyat":
        fark_uygula(t, kullanici, talep.neden, yeni_fiyat=Decimal(yeni))
    t.surum += 1
    t.save()


@api_view(["POST"])
def talep_onayla(request, pk):
    gerek(request, "yonetici")
    talep = get_object_or_404(Talep, pk=pk)
    if talep.durum != "ACIK":
        raise Hata("DURUM_GECERSIZ", 409, "Talep açık değil.")
    if talep.nesne == "odeme":
        o = Odeme.objects.get(pk=talep.nesne_id)
        o.durum = "IPTAL_EDILDI"
        o.save()
        for t in o.teslimatlar.all():
            t.durum = "KABUL_EDILDI"
            t.surum += 1
            t.save()
        o.farklar.update(odendi=False)
        Hareket.objects.create(uretici=o.uretici, zaman=simdi(), tur="ODEME_IPTAL", tutar=o.tutar,
                               borc_etkisi=SIFIR, aciklama=talep.neden)
        iz(request.user, "odeme", o.id, "iptal", "durum", "GECERLI", "IPTAL_EDILDI", talep.neden)
    else:
        teslimat_talebini_uygula(talep, request.user)
    talep.durum, talep.karar_veren = "ONAYLANDI", request.user
    talep.save()
    iz(request.user, "talep", talep.id, "onaylandi", "durum", "ACIK", "ONAYLANDI")
    return Response(talep_json(talep))


@api_view(["POST"])
def talep_reddet(request, pk):
    gerek(request, "yonetici")
    talep = get_object_or_404(Talep, pk=pk)
    neden = neden_al(request.data)
    if talep.durum != "ACIK":
        raise Hata("DURUM_GECERSIZ", 409, "Talep açık değil.")
    talep.durum, talep.karar_veren, talep.red_nedeni = "REDDEDILDI", request.user, neden
    talep.save()
    iz(request.user, "talep", talep.id, "reddedildi", "durum", "ACIK", "REDDEDILDI", neden)
    return Response(talep_json(talep))


# =================== Ödemeler (B-29–B-32, B-47) ===================
def odeme_json(o):
    return {"id": o.id, "uretici_id": o.uretici_id, "tutar": para_s(o.tutar), "yontem": o.yontem,
            "teslimatlar": [t.id for t in o.teslimatlar.order_by("id")],
            "farklar": [f.id for f in o.farklar.order_by("id")], "durum": o.durum,
            "zaman": yerel(o.zaman).isoformat()}


@api_view(["GET", "POST"])
def odemeler(request):
    """B-29–B-31, B-47. Kabul edilmiş teslimatlar ve eksik ödeme farkları (B-32) ödenir."""
    if request.method == "GET":
        gerek(request, "muhasebe", "yonetici")
        q = Odeme.objects.order_by("-zaman", "-id")
        if request.GET.get("uretici_id"):
            q = q.filter(uretici_id=request.GET["uretici_id"])
        return Response([odeme_json(o) for o in q[:100]])
    gerek(request, "muhasebe")
    d = request.data
    ids, fids = d.get("teslimat_idleri") or [], d.get("fark_idleri") or []
    if not isinstance(ids, list) or not isinstance(fids, list) or not (ids or fids):
        raise Hata("ZORUNLU_ALAN", 400, "teslimat_idleri ya da fark_idleri zorunludur.", "teslimat_idleri")
    ts = [get_object_or_404(Teslimat, pk=i) for i in ids]
    fs = [get_object_or_404(FarkAlacagi, pk=i) for i in fids]
    if len({t.uretici_id for t in ts} | {f.uretici_id for f in fs}) > 1:
        raise Hata("FARKLI_URETICI", 400, "Bir ödeme yalnızca tek bir üreticinin kalemlerini kapsar.")
    for t in ts:
        if t.durum == "ODENDI":
            raise Hata("ZATEN_ODENDI", 409, f"Teslimat #{t.id} zaten ödenmiş.")
        if t.durum != "KABUL_EDILDI":
            raise Hata("DURUM_GECERSIZ", 409, f"Teslimat #{t.id} kabul edilmemiş.")
    for f in fs:
        if f.odendi:
            raise Hata("ZATEN_ODENDI", 409, f"Fark #{f.id} zaten ödenmiş.")
    yontem = d.get("yontem")
    if yontem not in ("nakit", "havale"):
        raise Hata("GECERSIZ_ALAN", 400, "yontem nakit ya da havale olmalıdır.", "yontem")
    u = ts[0].uretici if ts else fs[0].uretici
    if yontem == "havale" and not u.iban:
        raise Hata("IBAN_YOK", 409, "Havale için kayıtlı IBAN yok.")
    tutar = sum((Decimal(t.hesap_kesin["odenecek"]) for t in ts), SIFIR) + sum((f.tutar for f in fs), SIFIR)
    if d.get("tutar") is not None and ondalik(d.get("tutar"), "tutar", 2) != tutar:
        raise Hata("TUTAR_UYUSMUYOR", 400, "Ödenen tutar sistemin hesapladığı tutara eşit olmalıdır.", "tutar")
    o = Odeme.objects.create(uretici=u, tutar=tutar, yontem=yontem, zaman=simdi())
    o.teslimatlar.set(ts)
    o.farklar.set(fs)
    for t in ts:
        t.durum = "ODENDI"
        t.surum += 1
        t.save()
    for f in fs:
        f.odendi = True
        f.save()
    Hareket.objects.create(uretici=u, zaman=simdi(), tur="ODEME", tutar=tutar, borc_etkisi=SIFIR,
                           aciklama=f"Ödeme #{o.id} ({yontem})")
    iz(request.user, "odeme", o.id, "olusturuldu", "tutar", None, para_s(tutar))
    return Response(odeme_json(o), status=201)


@api_view(["GET"])
def odeme(request, pk):
    gerek(request, "muhasebe", "yonetici")
    return Response(odeme_json(get_object_or_404(Odeme, pk=pk)))


@api_view(["POST"])
def odeme_iptal_talebi(request, pk):
    gerek(request, "muhasebe")
    o = get_object_or_404(Odeme, pk=pk)
    neden = neden_al(request.data)
    if o.durum != "GECERLI":
        raise Hata("DURUM_GECERSIZ", 409, "Ödeme zaten iptal edilmiş.")
    if acik_talep_var("odeme", o.id):
        raise Hata("ACIK_TALEP", 409, "Bu ödemede açık bir talep var.")
    talep = Talep.objects.create(nesne="odeme", nesne_id=o.id, alan="durum", eski_deger="GECERLI",
                                 yeni_deger="IPTAL_EDILDI", neden=neden, acan=request.user, zaman=simdi())
    iz(request.user, "talep", talep.id, "acildi", "durum", "GECERLI", "IPTAL_EDILDI", neden)
    return Response(talep_json(talep), status=201)


# =================== Stok ve raporlar (B-33–B-37) ===================
def stok_json():
    return {tur: {s: kg_s(m) for s, m in d.items()} for tur, d in stok_durumu().items()}


@api_view(["GET"])
def stok(request):
    gerek(request, "yonetici")
    return Response(stok_json())


@api_view(["POST"])
def stok_cikis(request):
    gerek(request, "yonetici")
    d = request.data
    tur, sinif = tur_al(d), sinif_al(d)
    miktar = ondalik(d.get("miktar_kg"), "miktar_kg", 1, "ONDALIK_FAZLA")
    if miktar <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Miktar sıfırdan büyük olmalıdır.", "miktar_kg")
    neden = d.get("neden")
    if neden not in ("satis", "fire", "kuruma"):
        raise Hata("GECERSIZ_ALAN", 400, "neden satis, fire ya da kuruma olmalıdır.", "neden")
    if stok_durumu()[tur][sinif] < miktar:
        raise Hata("STOK_YETERSIZ", 409, "Stok yetersiz.")
    stok_ekle(tur, sinif, -miktar, neden)
    iz(request.user, "stok", None, "cikis", f"{tur}-{sinif}", None, kg_s(miktar), neden)
    return Response(stok_json(), status=201)


# =================== Komisyoncu satışı (B-59–B-61) ===================
# B-35 değişmedi: genel stok çıkışında satışın ayrıntısı tutulmaz. İl dışı komisyoncu satışı, öğretim üyesinin
# önerisiyle ayrı ve ayrıntılı (alıcı, kg fiyatı, tutar) kaydedilir; stok kuralları (eksiye düşmez) aynıdır.
def alici_json(a):
    return {"id": a.id, "ad": a.ad, "sehir": a.sehir, "telefon": a.telefon, "aktif": a.aktif, "surum": a.surum}


@api_view(["GET", "POST"])
def alicilar(request):
    gerek(request, "yonetici")
    if request.method == "GET":
        return Response([alici_json(a) for a in Alici.objects.order_by("ad", "id")])
    d = request.data
    ad, sehir, tel = metin(d, "ad"), metin(d, "sehir"), metin(d, "telefon")
    if Alici.objects.filter(ad__iexact=ad, sehir__iexact=sehir).exists():
        raise Hata("ALICI_KAYITLI", 409, "Bu şehirde bu adla kayıtlı komisyoncu var.", "ad")
    a = Alici.objects.create(ad=ad, sehir=sehir, telefon=tel, olusturma=simdi())
    iz(request.user, "alici", a.id, "olusturuldu", "ad", None, f"{ad} ({sehir})")
    return Response(alici_json(a), status=201)


@api_view(["GET", "PATCH"])
def alici(request, pk):
    gerek(request, "yonetici")
    a = get_object_or_404(Alici, pk=pk)
    if request.method == "GET":
        return Response(alici_json(a))
    d = request.data
    surum_kontrol(a, d)
    for alan in ("ad", "sehir", "telefon"):
        if alan in d:
            yeni = metin(d, alan)
            iz(request.user, "alici", a.id, "guncellendi", alan, getattr(a, alan), yeni)
            setattr(a, alan, yeni)
    if "aktif" in d:
        if not isinstance(d["aktif"], bool):
            raise Hata("GECERSIZ_ALAN", 400, "aktif true/false olmalıdır.", "aktif")
        iz(request.user, "alici", a.id, "guncellendi", "aktif", a.aktif, d["aktif"])
        a.aktif = d["aktif"]
    a.surum += 1
    a.save()
    return Response(alici_json(a))


def satis_json(x):
    return {"id": x.id, "alici": {"id": x.alici_id, "ad": x.alici.ad, "sehir": x.alici.sehir}, "tur": x.tur,
            "sinif": x.sinif, "miktar_kg": kg_s(x.miktar), "kg_fiyat": para_s(x.kg_fiyat), "tutar": para_s(x.tutar),
            "durum": x.durum, "iptal_nedeni": x.iptal_nedeni, "zaman": yerel(x.zaman).isoformat()}


@api_view(["GET", "POST"])
def satislar(request):
    gerek(request, "yonetici")
    if request.method == "GET":  # tarih aralığı: baslangic, bitis (YYYY-AA-GG); alici_id
        q = Satis.objects.select_related("alici").order_by("zaman", "id")
        if request.GET.get("alici_id"):
            q = q.filter(alici_id=request.GET["alici_id"])
        b, s_ = parse_date(request.GET.get("baslangic") or ""), parse_date(request.GET.get("bitis") or "")
        return Response([satis_json(x) for x in q
                         if (not b or yerel(x.zaman).date() >= b) and (not s_ or yerel(x.zaman).date() <= s_)])
    d = request.data
    a = Alici.objects.filter(pk=d.get("alici_id")).first() if isinstance(d.get("alici_id"), int) else None
    if a is None:
        raise Hata("ALICI_YOK", 404, "Kayıtlı komisyoncu yok; önce komisyoncu kaydı açın.", "alici_id")
    tur, sinif = tur_al(d), sinif_al(d)
    miktar = ondalik(d.get("miktar_kg"), "miktar_kg", 1, "ONDALIK_FAZLA")
    if miktar <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Miktar sıfırdan büyük olmalıdır.", "miktar_kg")
    f = ondalik(d.get("kg_fiyat"), "kg_fiyat", 2)
    if f <= 0:
        raise Hata("GECERSIZ_ALAN", 400, "Kg fiyatı sıfırdan büyük olmalıdır.", "kg_fiyat")
    if not a.aktif:
        raise Hata("ALICI_PASIF", 409, "Komisyoncu pasif.")
    if stok_durumu()[tur][sinif] < miktar:  # B-35: stok eksiye düşmez
        raise Hata("STOK_YETERSIZ", 409, "Stok yetersiz.")
    x = Satis.objects.create(alici=a, tur=tur, sinif=sinif, miktar=miktar, kg_fiyat=f, tutar=para(miktar * f),
                             kullanici=request.user, zaman=simdi())
    stok_ekle(tur, sinif, -miktar, "komisyoncu_satisi", satis=x)
    iz(request.user, "satis", x.id, "olusturuldu", f"{tur}-{sinif}", None,
       f"{kg_s(miktar)} kg × {para_s(f)} = {para_s(x.tutar)}")
    return Response(satis_json(x), status=201)


@api_view(["GET"])
def satis(request, pk):
    gerek(request, "yonetici")
    return Response(satis_json(get_object_or_404(Satis, pk=pk)))


@api_view(["POST"])
def satis_iptal(request, pk):
    """B-61: Satış silinmez; yönetici neden yazarak iptal eder, miktar stoğa geri döner."""
    gerek(request, "yonetici")
    x = get_object_or_404(Satis, pk=pk)
    neden = neden_al(request.data)
    if x.durum != "GECERLI":
        raise Hata("DURUM_GECERSIZ", 409, "Satış zaten iptal edilmiş.")
    x.durum, x.iptal_nedeni = "IPTAL", neden
    x.save()
    stok_ekle(x.tur, x.sinif, x.miktar, "satis_iptal", satis=x)
    iz(request.user, "satis", x.id, "iptal", "durum", "GECERLI", "IPTAL", neden)
    return Response(satis_json(x))


@api_view(["GET"])
def rapor_gunluk_alim(request):
    gerek(request, "yonetici")
    bugun = yerel(simdi()).date()
    b = parse_date(request.GET.get("baslangic") or "") or bugun
    s = parse_date(request.GET.get("bitis") or "") or bugun
    sonuc = []
    for t in Teslimat.objects.select_related("uretici").order_by("tartim_ani", "id"):
        g = yerel(t.tartim_ani).date()
        if b <= g <= s:
            h = teslimat_hesabi(t)
            sonuc.append({"id": t.id, "tarih": g.isoformat(), "uretici": t.uretici.ad_soyad, "tur": t.tur,
                          "sinif": t.sinif, "net_kg": kg_s(t.net), "durum": t.durum,
                          "teslimat_tutari": h["teslimat_tutari"] if h else None})
    return Response(sonuc)


@api_view(["GET"])
def rapor_odenmemis(request):
    gerek(request, "muhasebe", "yonetici")
    sonuc = [{"tur": "TESLIMAT", "id": t.id, "uretici": {"id": t.uretici_id, "ad_soyad": t.uretici.ad_soyad},
              "odenecek": t.hesap_kesin["odenecek"]}
             for t in Teslimat.objects.filter(durum="KABUL_EDILDI").select_related("uretici").order_by("id")]
    sonuc += [{"tur": "FARK", "id": f.id, "uretici": {"id": f.uretici_id, "ad_soyad": f.uretici.ad_soyad},
               "odenecek": para_s(f.tutar), "teslimat_id": f.teslimat_id}
              for f in FarkAlacagi.objects.filter(odendi=False).select_related("uretici").order_by("id")]
    return Response(sonuc)


@api_view(["GET"])
def rapor_stok(request):
    gerek(request, "yonetici")
    from .models import StokHareket
    return Response({"mevcut": stok_json(),
                     "hareketler": [{"zaman": yerel(h.zaman).isoformat(), "tur": h.tur, "sinif": h.sinif,
                                     "miktar_kg": kg_s(h.miktar), "neden": h.neden, "teslimat_id": h.teslimat_id,
                                     "satis_id": h.satis_id}
                                    for h in StokHareket.objects.order_by("zaman", "id")]})


# =================== Randevular (B-49–B-57) ===================
def randevu_durumu(r, an=None):
    if r.durum == "ALINDI" and (an or simdi()) >= r.bitis:
        return "GELMEDI"
    return r.durum


def randevu_json(r):
    return {"id": r.id, "uretici_id": r.uretici_id, "baslangic": yerel(r.baslangic).isoformat(),
            "bitis": yerel(r.bitis).isoformat(), "durum": randevu_durumu(r)}


def randevu_yetkisi(request, r):
    if not (rol(request) in ("kantarci", "yonetici") or kendi_uretici(request, r.uretici)):
        raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")


@api_view(["GET", "POST"])
def randevular(request):
    r_ = rol(request)
    if request.method == "GET":
        gerek(request, "kantarci", "yonetici", "uretici")
        q = Randevu.objects.order_by("baslangic", "id")
        if r_ == "uretici":
            q = q.filter(uretici_id=request.user.profil.uretici_id)
        t = parse_date(request.GET.get("tarih") or "")
        return Response([randevu_json(r) for r in q if not t or yerel(r.baslangic).date() == t])
    if r_ == "uretici":
        u = request.user.profil.uretici
    elif r_ == "kantarci":
        u = Uretici.objects.filter(pk=request.data.get("uretici_id")).first()
        if u is None:
            raise Hata("URETICI_YOK", 404, "Üretici yok.", "uretici_id")
    else:
        raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
    bas = parse_datetime(str(request.data.get("baslangic") or ""))
    if bas is None or bas.tzinfo is None:
        raise Hata("GECERSIZ_ALAN", 400, "baslangic saat dilimiyle birlikte ISO 8601 olmalıdır.", "baslangic")
    yb, an = yerel(bas), simdi()
    if yb.minute not in (0, 30) or yb.second or yb.microsecond:
        raise Hata("GECERSIZ_ALAN", 400, "Randevu 30 dakikalık dilim başında olmalıdır.", "baslangic")
    if not u.aktif:
        raise Hata("URETICI_PASIF", 409, "Üretici pasif.")
    if bas <= an:
        raise Hata("GECERSIZ_ALAN", 400, "Başlamış bir dilime randevu alınamaz.", "baslangic")
    if (yb.date() - yerel(an).date()).days > 7:
        raise Hata("RANDEVU_UZAK", 400, "En fazla 7 gün sonrası için randevu alınabilir.", "baslangic")
    bitis = bas + yarim_saat()
    ar = mesai_araligi(yb.date())
    if not ar or not (ar[0] <= yb.time().replace(tzinfo=None) and yerel(bitis).time().replace(tzinfo=None) <= ar[1]):
        raise Hata("MESAI_DISI", 409, "Bu dilim mal kabul saatleri dışında.")
    dolu = Randevu.objects.filter(baslangic=bas, durum__in=("ALINDI", "GELDI")).count()
    if dolu >= ayar().dilim_kapasitesi:
        raise Hata("DILIM_DOLU", 409, "Bu dilim dolu.")
    r = Randevu.objects.create(uretici=u, baslangic=bas, bitis=bitis, zaman=an)
    iz(request.user, "randevu", r.id, "alindi", "baslangic", None, yb.isoformat())
    return Response(randevu_json(r), status=201)


@api_view(["GET"])
def randevu(request, pk):
    r = get_object_or_404(Randevu, pk=pk)
    randevu_yetkisi(request, r)
    return Response(randevu_json(r))


@api_view(["POST"])
def randevu_iptal(request, pk):
    r = get_object_or_404(Randevu, pk=pk)
    if not (rol(request) == "kantarci" or kendi_uretici(request, r.uretici)):
        raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
    if randevu_durumu(r) != "ALINDI":
        raise Hata("DURUM_GECERSIZ", 409, "Bu randevu iptal edilemez.")
    if simdi() > r.baslangic - timedelta(hours=1):
        raise Hata("IPTAL_SURESI_GECTI", 409, "Randevu en geç 1 saat önce iptal edilebilir.")
    r.durum = "IPTAL"
    r.save()
    iz(request.user, "randevu", r.id, "iptal", "durum", "ALINDI", "IPTAL")
    return Response(randevu_json(r))


# =================== Denetim izi (B-40) ===================
def denetim_json(k):
    return {"id": k.id, "zaman": yerel(k.zaman).isoformat(), "kullanici": k.kullanici, "nesne": k.nesne,
            "nesne_id": k.nesne_id, "islem": k.islem, "alan": k.alan, "eski": k.eski, "yeni": k.yeni,
            "neden": k.neden}


@api_view(["GET"])
def denetim_izi(request):
    gerek(request, "yonetici")
    q = Denetim.objects.order_by("id")
    if request.GET.get("nesne"):
        q = q.filter(nesne=request.GET["nesne"])
    if request.GET.get("id"):
        q = q.filter(nesne_id=request.GET["id"])
    return Response([denetim_json(k) for k in q])


@api_view(["GET"])
def denetim_kaydi(request, pk):
    gerek(request, "yonetici")
    return Response(denetim_json(get_object_or_404(Denetim, pk=pk)))
