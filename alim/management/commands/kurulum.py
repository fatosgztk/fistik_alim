from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from alim.models import Profil


class Command(BaseCommand):
    help = "İlk yönetici hesabını oluşturur (B-02). Sistemde kullanıcı varken çalışmaz."

    def add_arguments(self, parser):
        parser.add_argument("--kullanici_adi", required=True)
        parser.add_argument("--sifre", required=True)

    def handle(self, *args, **o):
        if User.objects.exists():
            raise CommandError("Sistemde zaten kullanıcı var; kurulum yalnızca bir kez yapılır.")
        u = User.objects.create_user(o["kullanici_adi"], password=o["sifre"])
        Profil.objects.create(kullanici=u, rol="yonetici")
        self.stdout.write(self.style.SUCCESS(f"Yönetici hesabı oluşturuldu: {u.username}"))
