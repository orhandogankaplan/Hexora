# Hexora

**A Turkish voice assistant for Windows, with your phone as a remote.** Say "Hey Hexora" (or press Ctrl + Alt + Space) and talk: open programs, set the volume, skip songs, set reminders, ask about the weather or the dollar rate. Hexora answers in a natural Turkish voice. Scan a QR code and you can talk to your PC from your phone too.

[Türkçe](README.tr.md)

![Hexora](https://github.com/orhandogankaplan/Hexora/releases/download/v3.0.0/home-dark.png)

## No AI key, no account

Speech recognition runs **on your PC** (Vosk, Turkish model, downloaded once, 35 MB). Commands are understood by Hexora's own rules for Turkish, so it knows "Spotify'ı aç", "spotifyı aç" and "spotifay aç" are the same thing. Weather, exchange rates and Wikipedia come from free services that need no key.

## What you can say

| | |
|---|---|
| **Programs** | Spotify'ı aç · Chrome'u kapat · YouTube'da lo-fi müzik aç · Google'da pizza tarifi ara |
| **Sound & music** | Sesi yüzde 30 yap · Sesi biraz kıs · Sustur · Şarkıyı geç · Bu şarkı ne |
| **Time** | Saat kaç · 10 dakikalık zamanlayıcı kur · Yarın 9'da toplantıyı hatırlat · Hatırlatıcılarımı oku |
| **Information** | Hava nasıl · Ankara'da yarın hava nasıl · Dolar kaç · 100 euro kaç lira · Mimar Sinan kimdir · 15 çarpı 23 |
| **PC** | Ekran görüntüsü al · Parlaklığı yüzde 70 yap · Masaüstünü göster · Bilgisayarı kilitle · 30 dakika sonra bilgisayarı kapat |
| **Writing** | Yaz: yarın görüşürüz (types it where you are) · Not al: süt ve ekmek · Notlarımı oku · Panoyu oku |
| **Chat** | Merhaba · Nasılsın · Fıkra anlat · Neler yapabilirsin |

| **Files & windows** | Dünkü PDF'i aç · İndirilenler klasörünü aç · Discord'a geç · Chrome'u sola yasla |
| **Music by name** | Tarkan'dan Şımarık çal |
| **Calendar & routines** | Yarın saat 3'te dişçi randevusu ekle · Bugün neyim var · Her sabah 9'da iş modunu aç |
| **More** | Günaydın (morning briefing) · Haberleri oku · Galatasaray maçı kaç kaç · Kapı İngilizce ne demek · 5 mil kaç kilometre · Pil kaç · İnternet hızım ne · Wi-Fi'ı kapat · Karanlık modu aç |

Several commands in one sentence work ("Spotify'ı aç ve sesi yüzde 30 yap"), and so does carrying on ("biraz daha"). After an answer Hexora keeps listening for five seconds, so a follow-up needs no wake word.

**Only "Hey Hexora" wakes it.** The wake listener knows everyday words too, so noise and other talk land on those; it only reacts to "hey" followed by the wake word, said clearly, louder than the room, and with sure recognition. A strict/normal/easy setting tunes it.

**Your own commands:** one sentence, several steps. "İş modu" can open VS Code and Spotify and set the volume to 25 %.

Shutting down always waits a minute, so "iptal et" can stop it.

## The phone

Hexora serves its own phone page over your Wi-Fi: no app, no account. Tap the microphone and talk (the phone's own speech recognition writes it down, or the PC's), or type. The PC does it; the answer appears on the phone and is spoken there, on the PC, or not at all. Reminders show up on the phone too.

Phones only give a web page the microphone over a secure connection, so Hexora makes its own certificate: the first time, the phone warns that the connection isn't private. Tap *Advanced* (or *Show details*) and continue.

## Better recognition, optional

Two Whisper models (150 MB or 480 MB) can write down your sentence after the fast recognizer has caught it. They hear Turkish better and also run on the PC.

**Free conversation, free of charge:** Hexora can install [Ollama](https://ollama.com) and a model that fits the PC (Gemma 3 1B/4B or Gemma 4 E4B) by itself; then everything Hexora doesn't know goes to an AI running on the PC itself, with no account, no key and no internet after the download. Or, with your own Gemini key, questions Hexora doesn't know go to Gemini, and "panodakini özetle / düzelt / cevap yaz" work on the clipboard.

## New in Hexora 3

- **Setup wizard:** the first start walks through language, your name and city, a microphone test, the speech model, trying "Hey Hexora" and the AI.
- **Understands files and the screen:** "summarize the report on my desktop", "what's on my screen", "pull out this table". When needed, the AI also runs Hexora's own commands (never risky ones like shutting down).
- **My documents:** ask questions about the Word, Excel, PowerPoint, PDF and text files in folders you pick.
- **Smart home:** Philips Hue (straight to the bridge) and Tuya, Xiaomi, IKEA, Shelly… through Home Assistant. "Turn off the living room lights", "make the lights blue", "set the AC to 22".
- **Message drafts:** add contacts and say "text Mom I'm on my way" or "email Ahmet: report is ready". Hexora fills in WhatsApp or e-mail; you press send.
- **Your own voice:** talk for 40 seconds with your ElevenLabs account and Hexora answers in your voice (needs a paid ElevenLabs plan).
- **English:** the window, speech recognition and Hexora's voice can be English (Settings › Language).
- **Updates itself:** tells you when a new version is out; if you used the installer, one click updates it.

## Voices

- **Natural voice** (default): Microsoft's neural Turkish voices, Emel or Ahmet. Free, needs internet.
- **Windows voice:** works offline.
- **ElevenLabs:** with your own key and voice. The key stays in `%APPDATA%\Hexora` and is never uploaded.

## Install

Download **Hexora-Kurulum.exe** from [Releases](../../releases) and run it; no Python needed, no admin rights. The setup wizard does the rest. (Or extract `Hexora-…-windows.zip` and run `Hexora.exe`.) If Windows Firewall asks, allow it (that's how the phone reaches the PC).

Or from source: install [Python 3.10+](https://www.python.org/downloads/) (tick *Add python.exe to PATH*), download this repository and double-click **install.bat**.

## Privacy

Your voice is turned into text on this PC. Hexora only goes online for weather, exchange rates, news, translation and Wikipedia questions, to speak with the natural voice, and once a day to look for updates. Settings, history, notes, contacts, the document index, paired phones, smart-home tokens and your keys live in `%APPDATA%\Hexora`, never in this folder and never on GitHub.

## Development

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m hexora
python -m unittest discover tests
```

| File | What it does |
|---|---|
| `hexora/turkish.py` | Turkish lower-casing, numbers in words ("yüzde otuz beş" → 35), times ("yarın dokuzda"). |
| `hexora/brain.py` | Understands a sentence and picks a skill; app names as speech recognition writes them. |
| `hexora/device.py` | Does it on Windows: apps, volume, brightness, media, power, typing, free web services. |
| `hexora/ears.py` | Microphone, wake word and offline speech recognition (Vosk). |
| `hexora/mouth.py` | The voice: edge-tts, ElevenLabs or Windows, with a cache. |
| `hexora/server.py`, `hexora/web/` | The phone link and the phone page. |
| `hexora/app.py` | The window, the floating orb and the tray icon. |

## License

MIT
