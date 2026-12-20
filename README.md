# Siirt Fıstığı Alım ve Üretici Ödeme Sistemi

BMH405 Yazılım Mühendisliği dönem projesi. Django + Django REST Framework.

## Kurulum (Windows, VS Code terminali)

Projeyi GitHub'dan indir (Code → Download ZIP ya da `git clone`) veya zip'i çıkar ve klasörü VS Code'da aç. Gereken: Python 3.10 veya üstü.

Proje klasöründe sırayla:

```
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py kurulum --kullanici_adi yonetici --sifre "Yonetici-1234"
```

`venv` klasörü zaten varsa ilk satırı atla. `python` bulunamazsa `python` yerine `py` yaz.

İsteğe bağlı, denemek için örnek veri (personel hesapları, mesai, kalite eşikleri, kesintiler ve bugünün fiyatları):

```
python manage.py ornek_veri
```

### Örnek hesaplar

| Rol | Kullanıcı adı | Şifre |
|---|---|---|
| Yönetici | `yonetici` | `Yonetici-1234` (kurulum komutunda verilen) |
| Kantarcı | `kantarci` | `Deneme-1234` |
| Kalite kontrolcü | `kalite` | `Deneme-1234` |
| Muhasebe | `muhasebe` | `Deneme-1234` |
| Üretici | üretici numarası (ör. `U-00001`) | Hesabı kantarcı açar ve geçici şifre verir; ilk girişte değiştirilir |

Personel hesapları `ornek_veri` komutuyla oluşur.

## Çalıştırma

Üç terminal açın (hepsinde önce `.\venv\Scripts\Activate.ps1`):

```
python kantar_simulator.py          # 1. terminal: kantar simülatörü (http://127.0.0.1:8100)
python analiz_simulator.py          # 2. terminal: analiz cihazı simülatörü (http://127.0.0.1:8101)
python manage.py runserver          # 3. terminal: site
```

Simülatörler açık kalmalıdır; kapatmak için Ctrl+C.

Tarayıcıda: http://127.0.0.1:8000/ (3D fıstıklı giriş ekranı). Giriş yapınca rolüne göre iş ekranları açılır. API: http://127.0.0.1:8000/api/v1/

### Kantar (B-10)

Kantarcı ekranında “Kantardan oku”ya basınca değer birkaç saniye oynar, sonra sabitlenir. Simülatör çalışmıyorsa elle giriş kendiliğinden açılır ve tartım “elle girildi” diye işaretlenir. Tartım kaynağı yönetici ekranında Ayarlar → Tartım kaynağı bölümünden değiştirilebilir. Simülatörü sabit değerle çalıştırmak için: `python kantar_simulator.py --sabit-brut 1050.0 --sabit-dara 50.0`

### Analiz cihazı (B-14)

Kalite kontrolcü ekranında “Cihazla ölç”e basınca çıtlak, kusurlu ve nem birkaç saniye oynar, sonra sabitlenir; “Ölç ve sınıflandır” sınıfı verir. Cihaz çalışırken değerler elle değiştirilemez. Analiz cihazı simülatörü çalışmıyorsa elle giriş kendiliğinden açılır ve ölçüm “elle girildi” diye işaretlenir. Kayıttan sonraki hatalar “Ölçüm düzeltme” talebiyle yönetici onayıyla düzeltilir. Ölçüm kaynağı Ayarlar → Ölçüm kaynağı bölümünden değiştirilebilir. Sabit değerle çalıştırmak için: `python analiz_simulator.py --sabit-citlak 85 --sabit-kusurlu 2 --sabit-nem 6`

### Komisyoncu satışı (B-59–B-61, öğretim üyesinin önerisi)

Yönetici → Komisyoncu satışı ekranında il dışı komisyoncu kaydedilir ve satış girilir (tür, sınıf, miktar, kg fiyatı; tutarı sistem hesaplar). Stok eksiye düşmez. Tahsilat sistem dışındadır. Satış silinmez; yönetici neden yazarak iptal eder ve mal stoğa döner. Genel stok çıkışı (satış, fire, kuruma) B-35'teki gibi yalnızca miktar olarak kalır.

### Sayı kutuları

Ağırlık, para ve oran kutularına yalnızca rakam ve tek bir virgül yazılabilir (ağırlıkta virgülden sonra en fazla 1, parada ve oranlarda en fazla 2 hane; oranlar en fazla 100). Nokta tuşu virgül yazar.

## Testler

```
pytest
```

Beklenen sonuç: 121 passed, 2 skipped (KK-83 performans ve KK-84 kullanılabilirlik elle ölçülür). Testlerde saat sabitlenir; kantar ve analiz cihazı portlarına sabit değer döndüren test cihazları bağlanır, böylece testler her çalıştırmada aynı sonucu verir.

GitHub'a her gönderimde (push) testler `.github/workflows/testler.yml` hattıyla kendiliğinden çalışır; sonuç deponun Actions sekmesinde görünür. Değişiklik isteğinde test dosyaları değiştiyse, bir insan `testler-onaylandi` etiketini eklemeden hat yeşil olmaz.

## Klasörler

- `fistik/`: proje ayarları ve adresler
- `alim/`: modeller, iş kuralları (`servis.py`), API (`views.py`), ekranlar (`templates/`, `static/`)
- `alim/static/js/fistik3d.js`: 3D fıstık sahnesi (three.js, internet gerektirmez)
- `kantar_simulator.py`: ayrı çalışan kantar simülatörü (B-10)
- `alim/kantar.py`: kantar portu
- `analiz_simulator.py`: ayrı çalışan analiz cihazı simülatörü (B-14)
- `alim/analiz_cihazi.py`: analiz cihazı portu
- `tests/`: kabul testleri (her test adı KK numarasını taşır)

`venv/` ve `db.sqlite3` depoya konmaz (`.gitignore`); kurulum adımlarıyla her bilgisayarda yeniden oluşur.
