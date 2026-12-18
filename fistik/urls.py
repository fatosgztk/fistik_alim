from django.urls import include, path

from alim import sayfalar

urlpatterns = [
    path("", sayfalar.giris_sayfasi, name="giris"),
    path("panel/", sayfalar.panel_sayfasi, name="panel"),
    path("api/v1/", include("alim.urls")),
]
