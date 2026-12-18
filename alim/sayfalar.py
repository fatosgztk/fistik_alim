from django.shortcuts import render


def giris_sayfasi(request):
    return render(request, "giris.html")


def panel_sayfasi(request):
    return render(request, "panel.html")
