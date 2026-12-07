# Insta Manager — Termux Edition

![Version](https://img.shields.io/badge/version-1.2.1-7950f2)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![Flask](https://img.shields.io/badge/Flask-3.x-000000)
![Platform](https://img.shields.io/badge/platform-Android%20%7C%20Termux-3DDC84)

**A local, mobile-friendly Instagram follow management tool for Android / Termux.**

Kendi Instagram hesabının takip ilişkilerini analiz etmek ve seçtiğin, seni geri takip etmeyen hesapları yönetmek için geliştirilmiş yerel Python web uygulaması. Root veya harici sunucu gerektirmez; Türkçe arayüz telefon tarayıcısında çalışır.

[English overview](#english-overview) · [Kurulum](#kurulum) · [Sürüm geçmişi](#sürüm-geçmişi) · [Güvenlik](#güvenlik-ve-sınırlamalar)

> [!WARNING]
> Bu proje Instagram/Meta ile bağlantılı değildir. Instagrapi resmî olmayan bir API istemcisidir. Otomatik erişim platform koşullarına aykırı olabilir ve hesap kısıtlaması veya askıya alınmasıyla sonuçlanabilir. Yalnızca kendi hesabında ve izinli kullanım için kullan; doğrulama veya istek sınırlarını atlatmaya çalışma. Hiçbir işlem miktarı güvenli kullanım garantisi değildir.

## Özellikler

- Kullanıcı adı, parola ve gerektiğinde iki faktörlü doğrulama koduyla giriş.
- Takipçi/takip edilen listelerini kullanıcı kimliğine göre karşılaştırma.
- Geri takip etmeyen, karşılıklı ve korunan hesap filtreleri; arama ve sayfalama.
- Kısmi analiz sonuçları ve eksik veri uyarıları.
- Çoklu seçim, işlem öncesi onay ve seçili hesapların takip ilişkisini yeniden doğrulama.
- Ayrı iş parçacığında sıralı işlem kuyruğu; yaklaşık 1,5 saniyelik durum güncellemeleri ve durdurma düğmesi.
- SQLite üzerinde korunan hesaplar ve başarılı işlem geçmişi; eksiksiz analiz için CSV dışa aktarma.
- Koyu temalı, dokunmatik ekran uyumlu Türkçe web arayüzü.

## Mimari

```mermaid
flowchart LR
    A[Android browser] -->|Local HTTP| B[Flask / Python]
    B --> C[Instagrapi client]
    C --> D[Instagram]
    B --> E[(Local SQLite)]
    B --> F[Sequential worker]
    F --> C
```

| Katman | Teknoloji |
| --- | --- |
| Sunucu | Python, Flask |
| Arayüz | HTML5, CSS3, Vanilla JavaScript |
| Instagram istemcisi | Instagrapi 3.2.26 |
| Yerel veri | SQLite |
| Çalışma ortamı | Android / Termux |

## Kurulum

Güncel Termux, internet bağlantısı ve Python 3.11+ hedeflenmektedir. Python ve native paket uyumluluğu cihaz ve Termux sürümüne göre değişebilir.

### GitHub üzerinden

```bash
pkg update
pkg install -y git
cd ~
git clone https://github.com/yusufthenurse/InstaManager-Termux.git insta_manager
cd insta_manager
bash install.sh
bash start.sh
```

Repo private ise önce GitHub kimlik doğrulaması gerekir. Alternatif olarak tam kaynak ZIP arşivini indir, Termux HOME dizinine aç ve `bash install.sh` çalıştır. ZIP ile kurulum için gerekirse `termux-setup-storage` ve `pkg install -y unzip` komutlarını kullan.

Tarayıcıdan **http://127.0.0.1:5000** adresini aç. Sunucuyu başka ağ arayüzlerine açma.

Sonraki çalıştırmalarda:

```bash
cd ~/insta_manager
bash start.sh
```

### Kullanım

1. Instagram giriş bilgilerini yerel arayüze gir; gerekirse 2FA kodunu kullan.
2. **Takipleri analiz et** düğmesiyle listeyi yükle.
3. **Geri takip etmeyen** filtresini seç; korumak istediklerini yıldızla işaretle.
4. İşlem yapılacak hesapları incele, seç ve açıkça onayla. Sadece uygun, korunmayan hesaplar işlenir.
5. İlerleme ekranını takip et. Gerekirse **İşlemi durdur** düğmesini kullan; başlamış ağ isteği tamamlanabilir.
6. Sonucu resmî Instagram uygulamasından doğrula. İşin bitince oturumu kapat ve Termux'ta `Ctrl+C` kullan.

## Sürüm geçmişi

| Sürüm | Tarih | Değişiklikler |
| --- | --- | --- |
| **v1.2.1** (güncel) | 06.12.2026 | Giriş ve analiz sırasında gereksiz beklemeye neden olan özel `request_timeout = 30` ayarı kaldırıldı; kütüphanenin varsayılan davranışı geri getirildi. |
| **v1.2** | 06.12.2026 | 10 hesaplık uygulama seçim sınırı kaldırıldı; bağımsız sıralı işlem kuyruğu, ilerleme göstergesi, durum sorgulama ve iptal eklendi. |
| **v1.1** | 06.12.2026 | Profil sayaçları ile liste sayıları farklı olduğunda kısmi sonuçları gösterme, önbelleksiz analiz ve işlem öncesi takip ilişkisi doğrulaması eklendi. |
| **v1.0** | 06.12.2026 | İlk sürüm: yerel Flask arayüzü, Instagram girişi/2FA, takip analizi, koruma listesi, CSV, işlem geçmişi ve 10 hesaplık seçim sınırı. |

Bu tablo geliştirme geçmişini gösterir; GitHub release veya tag oluşturulduğu anlamına gelmez. Bu kaynak paketi v1.2.1 uygulama dosyaları ve v1.0 kurulum betiklerini birlikte içerir.

## Dosya yapısı

```text
InstaManager-Termux/
├── app.py                 # Flask API ve işlem kuyruğu
├── install.sh             # Termux bağımlılık kurulumu
├── start.sh               # Yerel sunucuyu başlatır
├── requirements.txt       # Python bağımlılıkları
├── test_app.py            # Sahte istemci ile testler
├── templates/
│   └── index.html         # Mobil arayüz
├── static/
│   ├── app.js             # Arayüz mantığı
│   └── style.css          # Tasarım
├── .gitignore
└── README.md
```

`data/` ve `.venv/` yerel olarak oluşturulur; GitHub'a yüklenmemelidir.

## Güvenlik ve sınırlamalar

- Flask yalnızca `127.0.0.1:5000` üzerinde çalışır; host/origin ve CSRF kontrolleri bulunur. Tek yerel tarayıcı oturumu için tasarlanmıştır.
- Parola ve API oturum bilgileri uygulama tarafından dosyaya yazılmaz; oturum süresince istemci belleğinde bulunabilir. Tarayıcının parola saklama işlevi ayrıdır.
- SQLite dosyası hesap ve işlem bilgileri içerebilir. Bu dosyayı, oturum dosyalarını, şifreleri veya gerçek hesap ekran görüntülerini paylaşma.
- Analiz 15 dakika geçerlidir. Takipçi listesinin sayısı doğrulanamazsa çıkarma engellenir. Profil sayaçlarının eşleşmesi tek başına listenin eksiksizliğini garanti etmez.
- Her seçilen hesabın ilişkisi işlemden önce kontrol edilir. Belirsiz veya başarısız yanıtta işlem durur; uygulama otomatik tekrar yapmaz. Platform ve kütüphane davranışları değişebilir.
- Seçim sayısında uygulamanın eski 10 hesap sınırı yoktur; bu Instagram'ın sınırsız işlem kabul edeceği anlamına gelmez. HTTP gövdesi 8 MB ile sınırlıdır.
- Sayfa yenileme işlemi durdurmaz; Termux süreci sonlanırsa bellek içindeki kuyruk kaybolur. Yerel oturum kapatma, Instagram tarafındaki oturumu iptal etmez.

## Sorun giderme

| Sorun | Öneri |
| --- | --- |
| `.venv/lib64 Permission denied` | Projeyi `/storage/emulated/0` yerine Termux HOME dizinine taşı; hatalı sanal ortamı silip yeniden kur. |
| `py3compile` / paket hatası | `dpkg --configure -a` ile paket durumunu kontrol et; hata sürüyorsa Termux çıktısını incele. |
| Kısmi analiz | Eksik veri uyarısını kontrol et; takipçi listesi doğrulanamazsa işlem yapma. |
| Yavaş giriş veya analiz | v1.2.1 kullandığını ve bağlantıyı kontrol et. API yanıtları gecikebilir; kesin süre garantisi yoktur. |
| Instagram doğrulama/kısıtlama uyarısı | İşlemi durdur; resmî Instagram uygulamasındaki uyarıyı incele. |

## Testler

Kurulumdan sonra:

```bash
. .venv/bin/activate
python -m unittest -v test_app.py
```

Testler gerçek hesap kullanmaz; sahte Instagram istemcisiyle analiz, doğrulama, koruma, iptal, hata ve işlem kuyruğu akışlarını kapsar. Bu dağıtımda gerçek Instagram hesabıyla canlı test veya Android uçtan uca test gerçekleştirilmemiştir. API değişiklikleri nedeniyle çalışma garantisi verilmez.

## English overview

Insta Manager is a local Flask web application for analyzing your own Instagram follow relationships from an Android device running Termux. It offers a Turkish, touch-friendly UI, account search, non-mutual follow analysis, protected accounts, explicit selection and confirmation, sequential processing, progress updates, cancellation, local SQLite history and CSV export when analysis is complete.

**Installation:** clone the repository into Termux's home directory, run `bash install.sh`, then `bash start.sh`, and open `http://127.0.0.1:5000` in your phone browser. Do not expose the server to the network.

**Version history:** v1.0 introduced the initial UI and analysis; v1.1 added partial results and relationship verification; v1.2 added a background worker and removed the ten-account selection cap; v1.2.1 restored the library's default request pacing to fix unnecessary login and analysis delays.

**Disclaimer:** This is an unofficial tool, not affiliated with Instagram or Meta. Automated access may violate platform terms and result in restrictions. Use only on your own account with authorization. Do not bypass verification or rate limits. No live account or Android end-to-end testing was performed for this distribution.

## Kaynaklar / References

- [Termux](https://termux.dev/)
- [Flask](https://flask.palletsprojects.com/)
- [Instagrapi](https://github.com/subzeroid/instagrapi)
- [Instagram Terms of Use](https://www.instagram.com/about/legal/terms/)

## Lisans / License

Henüz bir lisans seçilmemiştir / No license has been selected yet.