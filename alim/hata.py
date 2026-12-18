"""Sözleşmedeki hata biçimi: {"hata": KOD, "mesaj": ..., "alan": ...}"""
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response


class Hata(Exception):
    def __init__(self, kod, http=400, mesaj=None, alan=None):
        super().__init__(kod)
        self.kod, self.http, self.mesaj, self.alan = kod, http, mesaj or kod, alan


def hata_cevap(kod, http, mesaj=None, alan=None):
    govde = {"hata": kod, "mesaj": mesaj or kod}
    if alan:
        govde["alan"] = alan
    return Response(govde, status=http)


def hata_isleyici(exc, context):
    if isinstance(exc, Hata):
        from rest_framework.views import set_rollback
        set_rollback()
        return hata_cevap(exc.kod, exc.http, exc.mesaj, exc.alan)
    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        r = hata_cevap("GIRIS_GEREKLI", 401, "Giriş yapmanız gerekiyor.")
        r["WWW-Authenticate"] = "Token"
        return r
    if isinstance(exc, exceptions.PermissionDenied):
        return hata_cevap("YETKI_YOK", 403, "Bu işleme yetkiniz yok.")
    if isinstance(exc, exceptions.MethodNotAllowed):
        return hata_cevap("YONTEM_YOK", 405, "Bu işlem desteklenmiyor.")
    if isinstance(exc, (exceptions.ParseError, exceptions.ValidationError)):
        return hata_cevap("GECERSIZ_ALAN", 400, "İstek geçersiz.")
    if isinstance(exc, (Http404, exceptions.NotFound)):
        return hata_cevap("BULUNAMADI", 404, "Kayıt bulunamadı.")
    return None
