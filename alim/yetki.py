from rest_framework.permissions import BasePermission

from .hata import Hata

PERSONEL = ("kantarci", "kalite_kontrolcu", "muhasebe", "yonetici")


class SifreKontrol(BasePermission):
    """Geçici şifreyle giren kullanıcı önce şifresini değiştirmelidir (B-56)."""

    def has_permission(self, request, view):
        u = request.user
        if u and u.is_authenticated and not request.path.endswith("/auth/sifre-degistir"):
            if u.profil.sifre_degistirilmeli:
                raise Hata("SIFRE_DEGISTIRILMELI", 403, "Önce şifrenizi değiştirmelisiniz.")
        return True


def rol(request):
    return request.user.profil.rol


def gerek(request, *roller):
    if rol(request) not in roller:
        raise Hata("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
