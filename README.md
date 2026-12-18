# Siirt Fıstığı Alım ve Üretici Ödeme Sistemi

BMH405 Yazılım Mühendisliği dönem projesi. Django + Django REST Framework.

## Kurulum (Windows, VS Code terminali)
Zip'in içindekileri, içinde `venv` klasörü olan `fistik_alim` klasörüne çıkar. Sonra:

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py kurulum --kullanici_adi yonetici --sifre "Yonetici-1234"

İsteğe bağlı, denemek için örnek veri (kantarci, kalite, muhasebe hesapları; şifre: Deneme-1234;
mesai, eşikler, kesintiler ve bugünün fiyatları):

    python manage.py ornek_veri

## Çalıştırma
Üç terminal açın (hepsinde önce `.\venv\Scripts\Activate.ps1`):

    python kantar_simulator.py          # 1. terminal: kantar simülatörü (http://127.0.0.1:8100)
    python analiz_simulator.py          # 2. terminal: analiz cihazı simülatörü (http://127.0.0.1:8101)
    python manage.py runserver          # 3. terminal: site

Kantarcı ekranında “Kantardan oku”ya basınca değer birkaç saniye oynar, sonra sabitlenir.
Simülatör çalışmıyorsa elle giriş kendiliğinden açılır ve tartım “elle girildi” diye işaretlenir.
Tartım kaynağı yönetici ekranında Ayarlar → Tartım kaynağı bölümünden değiştirilebilir.
Simülatörü sabit değerle çalıştırmak için: `python kantar_simulator.py --sabit-brut 1050.0 --sabit-dara 50.0`

Kalite kontrolcü ekranında “Cihazla ölç”e basınca çıtlak, kusurlu ve nem birkaç saniye oynar, sonra sabitlenir;
“Ölç ve sınıflandır” sınıfı verir (B-14). Cihaz çalışırken değerler elle değiştirilemez. Analiz cihazı simülatörü
çalışmıyorsa elle giriş kendiliğinden açılır ve ölçüm “elle girildi” diye işaretlenir. Kayıttan sonraki hatalar
“Ölçüm düzeltme” talebiyle yönetici onayıyla düzeltilir. Ölçüm kaynağı Ayarlar → Ölçüm kaynağı bölümünden değiştirilebilir.
Sabit değerle çalıştırmak için: `python analiz_simulator.py --sabit-citlak 85 --sabit-kusurlu 2 --sabit-nem 6`

Komisyoncu satışı (B-59–B-61, öğretim üyesinin önerisi): Yönetici → Komisyoncu satışı ekranında il dışı
komisyoncu kaydedilir ve satış girilir (tür, sınıf, miktar, kg fiyatı; tutarı sistem hesaplar). Stok eksiye düşmez.
Tahsilat sistem dışındadır. Satış silinmez; yönetici neden yazarak iptal eder ve mal stoğa döner.
Genel stok çıkışı (satış, fire, kuruma) B-35'teki gibi yalnızca miktar olarak kalır.

Ağırlık, para ve oran kutularına yalnızca rakam ve tek bir virgül yazılabilir (ağırlıkta virgülden sonra en fazla
1, parada ve oranlarda en fazla 2 hane; oranlar en fazla 100). Nokta tuşu virgül yazar.

Tarayıcıda: http://127.0.0.1:8000/  (3D fıstıklı giriş ekranı)
Giriş yapınca rolüne göre iş ekranları açılır. API: http://127.0.0.1:8000/api/v1/

## Testler
    pytest

Beklenen sonuç: 119 passed, 2 skipped (KK-83 performans ve KK-84 kullanılabilirlik elle ölçülür).

## Klasörler
- fistik/: proje ayarları ve adresler
- alim/: modeller, iş kuralları (servis.py), API (views.py), ekranlar (templates/, static/)
- alim/static/js/fistik3d.js: 3D fıstık sahnesi (three.js, internet gerektirmez)
- kantar_simulator.py: ayrı çalışan kantar simülatörü (B-10)
- alim/kantar.py: kantar portu
- analiz_simulator.py: ayrı çalışan analiz cihazı simülatörü (B-14)
- alim/analiz_cihazi.py: analiz cihazı portu
- tests/: kabul testleri (her test adı KK numarasını taşır)
