# Hexora

**Windows için Türkçe sesli asistan; telefonun da kumandası.** "Hey Hexora" de (ya da Ctrl + Alt + Boşluk'a bas) ve konuş: program aç, sesi ayarla, şarkı geç, hatırlatıcı kur, hava durumunu ya da doları sor. Hexora doğal bir Türkçe sesle cevap verir. QR kodu okutursan bilgisayarınla telefonundan da konuşursun.

[English](README.md)

![Hexora](https://github.com/orhandogankaplan/Hexora/releases/download/v3.0.0/home-dark.png)

## Yapay zeka anahtarı yok, hesap yok

Konuşma tanıma **bilgisayarında** çalışır (Vosk, Türkçe model, bir kez indirilir, 35 MB). Komutları Hexora'nın kendi Türkçe kuralları anlar; "Spotify'ı aç", "spotifyı aç" ve "spotifay aç"ın aynı şey olduğunu bilir. Hava durumu, döviz ve Vikipedi anahtar gerektirmeyen ücretsiz servislerden gelir.

## Neler diyebilirsin

| | |
|---|---|
| **Programlar** | Spotify'ı aç · Chrome'u kapat · YouTube'da lo-fi müzik aç · Google'da pizza tarifi ara |
| **Ses ve müzik** | Sesi yüzde 30 yap · Sesi biraz kıs · Sustur · Şarkıyı geç · Bu şarkı ne |
| **Zaman** | Saat kaç · 10 dakikalık zamanlayıcı kur · Yarın 9'da toplantıyı hatırlat · Hatırlatıcılarımı oku |
| **Bilgi** | Hava nasıl · Ankara'da yarın hava nasıl · Dolar kaç · 100 euro kaç lira · Mimar Sinan kimdir · 15 çarpı 23 |
| **Bilgisayar** | Ekran görüntüsü al · Parlaklığı yüzde 70 yap · Masaüstünü göster · Bilgisayarı kilitle · 30 dakika sonra bilgisayarı kapat |
| **Yazı** | Yaz: yarın görüşürüz (bulunduğun yere yazar) · Not al: süt ve ekmek · Notlarımı oku · Panoyu oku |
| **Sohbet** | Merhaba · Nasılsın · Fıkra anlat · Neler yapabilirsin |

| **Dosyalar ve pencereler** | Dünkü PDF'i aç · İndirilenler klasörünü aç · Discord'a geç · Chrome'u sola yasla |
| **İsimle şarkı** | Tarkan'dan Şımarık çal |
| **Takvim ve rutinler** | Yarın saat 3'te dişçi randevusu ekle · Bugün neyim var · Her sabah 9'da iş modunu aç |
| **Daha fazlası** | Günaydın (sabah özeti) · Haberleri oku · Galatasaray maçı kaç kaç · Kapı İngilizce ne demek · 5 mil kaç kilometre · Pil kaç · İnternet hızım ne · Wi-Fi'ı kapat · Karanlık modu aç |

Tek cümlede birden çok komut çalışır ("Spotify'ı aç ve sesi yüzde 30 yap"), devam etmek de ("biraz daha"). Cevaptan sonra Hexora 5 saniye daha dinler; devam etmek için yeniden seslenmen gerekmez.

**Sadece "Hey Hexora" açar.** Uyandırma dinleyicisi gündelik kelimeleri de bilir; gürültü ve başka konuşmalar onlara düşer. Yalnızca "hey" ve ardından uyandırma kelimesi net, odadan yüksek ve emin şekilde duyulunca açılır. Sıkı/normal/kolay ayarıyla inceltebilirsin.

**Kendi komutların:** tek cümle, birkaç iş. "İş modu" deyince VS Code ve Spotify açılır, ses yüzde 25 olur.

Bilgisayarı kapatma her zaman bir dakika bekler; "iptal et" dersen durur.

## Telefon

Hexora telefon sayfasını kendi Wi-Fi ağın üzerinden sunar: uygulama yok, hesap yok. Mikrofona dokunup konuşursun (telefonun kendi tanıması ya da bilgisayarınki yazar) ya da yazarsın. İşi bilgisayar yapar; cevap telefonda görünür ve istersen telefonda, istersen bilgisayarda söylenir. Hatırlatmalar telefona da düşer.

Telefonlar mikrofonu sadece güvenli bağlantıdaki sayfalara verdiği için Hexora kendi sertifikasını üretir. İlk seferde telefon "bağlantı gizli değil" der: *Gelişmiş*'e (ya da *Ayrıntıları göster*'e) dokunup devam et.

## Daha iyi tanıma (isteğe bağlı)

İki Whisper modeli (150 MB ya da 480 MB), hızlı tanıyıcının yakaladığı cümleyi yeniden yazar. Türkçeyi daha iyi duyar, yine bilgisayarında çalışır.

**Ücretsiz serbest sohbet:** Hexora, [Ollama](https://ollama.com)'yı ve bilgisayara uygun bir modeli (Gemma 3 1B/4B ya da Gemma 4 E4B) kendisi kurabilir; sonra Hexora'nın bilmediği her şey bilgisayarın kendisinde çalışan yapay zekaya gider. Hesap, anahtar, indirmeden sonra internet gerekmez. İstersen kendi Gemini anahtarınla da kullanabilirsin: Hexora'nın bilmediği sorular Gemini'ye gider; "panodakini özetle / düzelt / cevap yaz" da çalışır.

## Yeni: Hexora 3

- **Kurulum sihirbazı:** ilk açılışta dil, adın ve şehrin, mikrofon testi, konuşma modeli, "Hey Hexora" denemesi ve yapay zeka adım adım hazırlanır.
- **Dosyaları ve ekranı anlar:** "masaüstündeki raporu özetle", "ekranda ne var", "bu tabloyu çıkar". Yapay zeka gerektiğinde Hexora'nın kendi komutlarını da çalıştırır (bilgisayarı kapatmak gibi riskli işler hariç).
- **Belgelerim:** seçtiğin klasörlerdeki Word, Excel, PowerPoint, PDF ve metin dosyalarına soru sor: "belgelerimde kira depozitosu ne kadar".
- **Akıllı ev:** Philips Hue (doğrudan bridge'e) ve Home Assistant üzerinden Tuya, Xiaomi, IKEA, Shelly… "Salon ışıklarını kapat", "ışıkları mavi yap", "klimayı 22 derece yap".
- **Mesaj taslakları:** kişilerini ekle, "anneme geliyorum yaz" ya da "Ahmet'e mail at: rapor hazır" de. Hexora WhatsApp'ı ya da e-postayı doldurur; gönder tuşuna sen basarsın.
- **Kendi sesin:** ElevenLabs hesabınla 40 saniye konuş, Hexora senin sesinle cevap versin (ElevenLabs'in ücretli planı gerekir).
- **İngilizce:** pencere, konuşma tanıma ve Hexora'nın sesi İngilizce olabilir (Ayarlar › Dil).
- **Kendiliğinden güncellenir:** yeni sürüm çıkınca haber verir; kurulum programıyla kurduysan tek tıkla günceller.

## Sesler

- **Doğal ses** (varsayılan): Microsoft'un Türkçe sesleri, Emel ya da Ahmet. Ücretsiz, internet gerekir.
- **Windows sesi:** internetsiz çalışır.
- **ElevenLabs:** kendi anahtarın ve sesinle. Anahtar `%APPDATA%\Hexora` içinde durur, hiçbir yere yüklenmez.

## Kurulum

[Releases](../../releases) sayfasından **Hexora-Kurulum.exe**'yi indir ve çalıştır; Python gerekmez, yönetici izni istemez. Kurulum sihirbazı gerisini halleder. (Kurulumsuz istersen `Hexora-…-windows.zip`'i çıkar ve `Hexora.exe`'yi çalıştır.) Windows Güvenlik Duvarı sorarsa izin ver (telefon bilgisayara bu yolla ulaşır).

Ya da kaynak koddan: [Python 3.10+](https://www.python.org/downloads/) kur (*Add python.exe to PATH* kutusunu işaretle), bu depoyu indir ve **install.bat**'a çift tıkla.

## Gizlilik

Sesin bu bilgisayarda yazıya çevrilir. Hexora internete yalnızca hava, döviz, haber, çeviri ve Vikipedi soruları için, doğal sesle konuşmak için ve günde bir kez güncelleme bakmak için çıkar. Ayarlar, geçmiş, notlar, kişiler, belge dizini, eşleşen telefonlar, akıllı ev jetonları ve anahtarların bu klasörde değil `%APPDATA%\Hexora` içinde durur; GitHub'a hiçbir zaman gitmez.

## Lisans

MIT
