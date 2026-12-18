from django.contrib.auth.models import User
from django.db import models

TURLER = [("kuru", "Kuru"), ("yas", "Yaş")]
SINIFLAR = ["1", "2", "3"]


class Uretici(models.Model):
    uretici_no = models.CharField(max_length=10, unique=True, null=True, blank=True)
    ad_soyad = models.CharField(max_length=150)
    tc_kimlik_no = models.CharField(max_length=11, unique=True)
    telefon = models.CharField(max_length=20)
    koy_adres = models.CharField(max_length=250, blank=True, default="")
    iban = models.CharField(max_length=34, blank=True, default="")
    kvkk_aydinlatma = models.BooleanField(default=False)
    aktif = models.BooleanField(default=True)
    surum = models.PositiveIntegerField(default=1)
    olusturma = models.DateTimeField()

    def __str__(self):
        return f"{self.uretici_no} {self.ad_soyad}"


class Profil(models.Model):
    ROLLER = ["yonetici", "kantarci", "kalite_kontrolcu", "muhasebe", "uretici"]
    kullanici = models.OneToOneField(User, on_delete=models.PROTECT, related_name="profil")
    rol = models.CharField(max_length=20)
    uretici = models.OneToOneField(Uretici, null=True, blank=True, on_delete=models.PROTECT, related_name="hesap")
    sifre_degistirilmeli = models.BooleanField(default=False)
    hatali_deneme = models.PositiveIntegerField(default=0)
    kilit_bitis = models.DateTimeField(null=True, blank=True)
    surum = models.PositiveIntegerField(default=1)


class MesaiHaftalik(models.Model):
    gun = models.PositiveSmallIntegerField(unique=True)  # 0 = pazartesi
    acilis = models.TimeField(null=True, blank=True)
    kapanis = models.TimeField(null=True, blank=True)
    kapali = models.BooleanField(default=False)


class MesaiIstisna(models.Model):
    tarih = models.DateField(unique=True)
    acilis = models.TimeField(null=True, blank=True)
    kapanis = models.TimeField(null=True, blank=True)
    kapali = models.BooleanField(default=False)


class Ayar(models.Model):
    dilim_kapasitesi = models.PositiveIntegerField(default=1)
    tartim_kaynagi = models.CharField(max_length=10, default="simulator")  # simulator | elle (B-10)
    olcum_kaynagi = models.CharField(max_length=10, default="simulator")  # simulator | elle (B-14)


class KaliteEsik(models.Model):
    tur = models.CharField(max_length=5, choices=TURLER)
    sinif = models.CharField(max_length=1)
    citlak_en_az = models.DecimalField(max_digits=5, decimal_places=2)
    kusurlu_en_fazla = models.DecimalField(max_digits=5, decimal_places=2)
    nem_en_fazla = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        unique_together = [("tur", "sinif")]


class Fiyat(models.Model):
    tur = models.CharField(max_length=5, choices=TURLER)
    sinif = models.CharField(max_length=1)
    fiyat = models.DecimalField(max_digits=12, decimal_places=2)
    gecerlilik = models.DateTimeField()
    girilen_gun = models.DateField()


class Kesinti(models.Model):
    ad = models.CharField(max_length=100)
    tip = models.CharField(max_length=5)  # oran | sabit
    surum = models.PositiveIntegerField(default=1)


class KesintiDeger(models.Model):
    kesinti = models.ForeignKey(Kesinti, on_delete=models.PROTECT, related_name="degerler")
    deger = models.DecimalField(max_digits=12, decimal_places=2)
    gecerlilik = models.DateTimeField()


class Teslimat(models.Model):
    uretici = models.ForeignKey(Uretici, on_delete=models.PROTECT, related_name="teslimatlar")
    tur = models.CharField(max_length=5, choices=TURLER)
    brut = models.DecimalField(max_digits=10, decimal_places=1)
    dara = models.DecimalField(max_digits=10, decimal_places=1)
    tartim_ani = models.DateTimeField()
    getiren_kendisi = models.BooleanField(default=True)
    getiren_ad = models.CharField(max_length=150, blank=True, default="")
    brut_kaynak = models.CharField(max_length=10, default="elle")  # kantar | elle (B-10)
    dara_kaynak = models.CharField(max_length=10, default="elle")
    durum = models.CharField(max_length=20, default="TARTILDI")
    sinif = models.CharField(max_length=10, null=True, blank=True)
    itiraz_yapildi = models.BooleanField(default=False)
    itiraz_acik = models.BooleanField(default=False)
    iptal_nedeni = models.CharField(max_length=250, blank=True, default="")
    kabul_zamani = models.DateTimeField(null=True, blank=True)
    hesap_kesin = models.JSONField(null=True, blank=True)
    surum = models.PositiveIntegerField(default=1)

    @property
    def net(self):
        return self.brut - self.dara


class KantarOkuma(models.Model):
    """Kantar portundan okunan sabitlenmiş değer. Bir teslimatta yalnızca bir kez kullanılır."""
    olcum = models.CharField(max_length=5)  # brut | dara
    deger = models.DecimalField(max_digits=10, decimal_places=1)
    kullanici = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    zaman = models.DateTimeField()
    teslimat = models.ForeignKey("Teslimat", null=True, blank=True, on_delete=models.PROTECT, related_name="okumalar")


class Olcum(models.Model):
    teslimat = models.ForeignKey(Teslimat, on_delete=models.PROTECT, related_name="olcumler")
    citlak = models.DecimalField(max_digits=5, decimal_places=2)
    kusurlu = models.DecimalField(max_digits=5, decimal_places=2)
    nem = models.DecimalField(max_digits=5, decimal_places=2)
    zaman = models.DateTimeField()
    gecerli = models.BooleanField(default=True)
    kaynak = models.CharField(max_length=10, default="elle")  # cihaz | elle | duzeltme (B-14)


class CihazOkuma(models.Model):
    """Analiz cihazı portundan okunan hazır sonuç. Yalnızca o numunenin teslimatında ve bir kez kullanılır."""
    teslimat = models.ForeignKey("Teslimat", on_delete=models.PROTECT, related_name="cihaz_okumalari")
    citlak = models.DecimalField(max_digits=5, decimal_places=2)
    kusurlu = models.DecimalField(max_digits=5, decimal_places=2)
    nem = models.DecimalField(max_digits=5, decimal_places=2)
    kullanici = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    zaman = models.DateTimeField()
    olcum = models.OneToOneField(Olcum, null=True, blank=True, on_delete=models.PROTECT, related_name="okuma")


class Talep(models.Model):
    nesne = models.CharField(max_length=20)  # teslimat | odeme
    nesne_id = models.BigIntegerField()
    alan = models.CharField(max_length=30)
    eski_deger = models.JSONField(null=True, blank=True)
    yeni_deger = models.JSONField(null=True, blank=True)
    neden = models.CharField(max_length=250)
    durum = models.CharField(max_length=15, default="ACIK")
    acan = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    karar_veren = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    red_nedeni = models.CharField(max_length=250, blank=True, default="")
    zaman = models.DateTimeField()


class Hareket(models.Model):
    """Üretici ekstresi. borc_etkisi > 0 borcu artırır, < 0 azaltır (B-25)."""
    uretici = models.ForeignKey(Uretici, on_delete=models.PROTECT, related_name="hareketler")
    zaman = models.DateTimeField()
    tur = models.CharField(max_length=20)
    tutar = models.DecimalField(max_digits=14, decimal_places=2)
    borc_etkisi = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    teslimat = models.ForeignKey(Teslimat, null=True, blank=True, on_delete=models.PROTECT)
    aciklama = models.CharField(max_length=250, blank=True, default="")


class FarkAlacagi(models.Model):
    """B-32: Eksik ödeme farkı. Önce borçtan düşülür, kalanı muhasebe öder."""
    uretici = models.ForeignKey(Uretici, on_delete=models.PROTECT, related_name="fark_alacaklari")
    teslimat = models.ForeignKey(Teslimat, null=True, blank=True, on_delete=models.PROTECT)
    tutar = models.DecimalField(max_digits=14, decimal_places=2)
    odendi = models.BooleanField(default=False)
    aciklama = models.CharField(max_length=250, blank=True, default="")
    zaman = models.DateTimeField()


class Odeme(models.Model):
    uretici = models.ForeignKey(Uretici, on_delete=models.PROTECT)
    tutar = models.DecimalField(max_digits=14, decimal_places=2)
    yontem = models.CharField(max_length=10)
    durum = models.CharField(max_length=15, default="GECERLI")
    zaman = models.DateTimeField()
    teslimatlar = models.ManyToManyField(Teslimat, related_name="odemeler")
    farklar = models.ManyToManyField("FarkAlacagi", related_name="odemeler")


class Alici(models.Model):
    """B-59: İl dışı komisyoncu (alıcı). Silinmez, pasifleştirilir."""
    ad = models.CharField(max_length=150)
    sehir = models.CharField(max_length=60)
    telefon = models.CharField(max_length=20)
    aktif = models.BooleanField(default=True)
    surum = models.PositiveIntegerField(default=1)
    olusturma = models.DateTimeField()


class Satis(models.Model):
    """B-59–B-61: Komisyoncu satışı. Tutar = miktar × kg fiyatı (kuruşa yarım yukarı, B-42). Silinmez, iptal edilir."""
    alici = models.ForeignKey(Alici, on_delete=models.PROTECT, related_name="satislar")
    tur = models.CharField(max_length=5, choices=TURLER)
    sinif = models.CharField(max_length=1)
    miktar = models.DecimalField(max_digits=12, decimal_places=1)
    kg_fiyat = models.DecimalField(max_digits=12, decimal_places=2)
    tutar = models.DecimalField(max_digits=16, decimal_places=2)
    durum = models.CharField(max_length=10, default="GECERLI")  # GECERLI | IPTAL
    iptal_nedeni = models.CharField(max_length=250, blank=True, default="")
    kullanici = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    zaman = models.DateTimeField()


class StokHareket(models.Model):
    tur = models.CharField(max_length=5, choices=TURLER)
    sinif = models.CharField(max_length=1)
    miktar = models.DecimalField(max_digits=12, decimal_places=1)
    neden = models.CharField(max_length=30)
    teslimat = models.ForeignKey(Teslimat, null=True, blank=True, on_delete=models.PROTECT)
    zaman = models.DateTimeField()
    satis = models.ForeignKey(Satis, null=True, blank=True, on_delete=models.PROTECT, related_name="stok_hareketleri")


class Randevu(models.Model):
    uretici = models.ForeignKey(Uretici, on_delete=models.PROTECT, related_name="randevular")
    baslangic = models.DateTimeField()
    bitis = models.DateTimeField()
    durum = models.CharField(max_length=10, default="ALINDI")
    zaman = models.DateTimeField()


class Denetim(models.Model):
    """B-40: Denetim izi. Yalnızca eklenir."""
    zaman = models.DateTimeField()
    kullanici = models.CharField(max_length=150)
    nesne = models.CharField(max_length=30)
    nesne_id = models.BigIntegerField(null=True)
    islem = models.CharField(max_length=40)
    alan = models.CharField(max_length=40, blank=True, default="")
    eski = models.TextField(null=True, blank=True)
    yeni = models.TextField(null=True, blank=True)
    neden = models.CharField(max_length=250, blank=True, default="")
