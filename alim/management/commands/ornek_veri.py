"""Deneme için örnek veri: personel hesapları, mesai, kapasite, kalite eşikleri, kesintiler ve bugünün fiyatları.
Değerler Problem Tanımı belgesindeki Ek-A örnekleridir; gerçek kullanımda firma kendi değerlerini girer."""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from alim.models import Ayar, Fiyat, KaliteEsik, Kesinti, KesintiDeger, MesaiHaftalik, Profil
from alim.servis import simdi, yerel


class Command(BaseCommand):
    help = "Örnek personel ve ayarları ekler (yalnızca deneme için)."

    def handle(self, *args, **o):
        for ad, rol in (("kantarci", "kantarci"), ("kalite", "kalite_kontrolcu"), ("muhasebe", "muhasebe")):
            if not User.objects.filter(username=ad).exists():
                u = User.objects.create_user(ad, password="Deneme-1234")
                Profil.objects.create(kullanici=u, rol=rol)
        for g in range(7):
            MesaiHaftalik.objects.update_or_create(gun=g, defaults={"acilis": "08:00", "kapanis": "18:00", "kapali": False})
        a = Ayar.objects.first() or Ayar()
        a.dilim_kapasitesi = 2
        a.tartim_kaynagi = "simulator"
        a.olcum_kaynagi = "simulator"
        a.save()
        esik = {"kuru": {"1": (80, 3, 7), "2": (60, 6, 9), "3": (40, 10, 12)},
                "yas": {"1": (80, 3, 40), "2": (60, 6, 45), "3": (40, 10, 50)}}
        for tur, d in esik.items():
            for s, (c, k, n) in d.items():
                KaliteEsik.objects.update_or_create(tur=tur, sinif=s, defaults={
                    "citlak_en_az": c, "kusurlu_en_fazla": k, "nem_en_fazla": n})
        an = simdi()
        if not Kesinti.objects.exists():
            for ad, tip, deger in (("Stopaj", "oran", "2"), ("Borsa tescil", "oran", "0.2"), ("Çuval", "sabit", "50")):
                KesintiDeger.objects.create(kesinti=Kesinti.objects.create(ad=ad, tip=tip), deger=deger, gecerlilik=an)
        for tur, fiyatlar in (("kuru", ("300", "270", "240")), ("yas", ("150", "135", "120"))):
            for s, f in zip(("1", "2", "3"), fiyatlar):
                Fiyat.objects.create(tur=tur, sinif=s, fiyat=f, gecerlilik=an, girilen_gun=yerel(an).date())
        self.stdout.write(self.style.SUCCESS(
            "Örnek veri eklendi. Personel şifresi: Deneme-1234 (kantarci, kalite, muhasebe)."))
