"""The window in English. Texts are written in Turkish in the code; this table gives the English.
A text missing here simply stays Turkish."""

from __future__ import annotations

LANG = ["tr"]


def tt(s: str) -> str:
    if LANG[0] != "en" or not s:
        return s
    return EN.get(s, s)


EN = {
    # navigation
    "Konuşma": "Conversation", "Neler yapabilir": "What it can do", "Komutlar ve rutinler": "Commands and routines",
    "Takvim": "Calendar", "Düzeltmeler": "Corrections", "İstatistik": "Statistics", "Yapay zeka": "AI",
    "Telefon": "Phone", "Ses ve dinleme": "Voice and listening", "Ayarlar": "Settings", "Hexora'yı kapat": "Quit Hexora",
    "Akıllı ev ve kişiler": "Smart home and contacts",
    # home
    "Türkçe ses modelini indir · 35 MB": "Download the speech model · 35 MB", "Dinle": "Listen", "Kur": "Set up",
    "Temizle": "Clear", "Gönder": "Send",
    "Yazarak da söyleyebilirsin — örneğin: Spotify'ı aç ve sesi yüzde 30 yap":
        "You can also type — for example: open Spotify and set volume to 30",
    "Birine tıkla, hemen dene. Aynısını söyleyebilir ya da yazabilirsin.":
        "Click one to try it. You can say or type the same thing.",
    "Sohbet yeteneği ekle": "Add chat",
    "Hexora'nın bilmediği sorulara da cevap versin. Ücretsiz, bu bilgisayarda çalışır, hesap ya da anahtar gerekmez.":
        "Let Hexora answer questions it doesn't know. Free, runs on this computer, no account or key needed.",
    "Bugün": "Today", "Ses modeli gerekiyor": "Speech model needed",
    "Konuşmanı anlamak için Türkçe modeli bir kez indirmem gerek. Model bu bilgisayarda çalışır; sesin hiçbir yere gönderilmez. O zamana kadar yazarak kullanabilirsin.":
        "To understand you I need to download the speech model once. It runs on this computer; your voice is never sent anywhere. Until then you can type.",
    "Konuşmayı bitirdiğinde kendiliğinden anlar.": "It notices by itself when you finish speaking.",
    "Söylediklerin ve Hexora'nın yaptıkları burada listelenir.": "What you say and what Hexora does is listed here.",
    "Henüz komut yok. Biraz konuşalım!": "No commands yet. Let's talk!",
    "Mikrofon kapalı": "Microphone off", "Yazarak kullanabilirsin.": "You can type instead.", "Hazır": "Ready",
    "Dinle'ye tıkla": "Click Listen", "Dinliyorum": "Listening", "Düşünüyor": "Thinking", "Konuşuyor": "Speaking",
    "Sen": "You", "Duyamadım.": "I didn't hear that.", "Hazır! Artık konuşabilirsin.": "Ready! You can talk now.",
    "İndiriliyor…": "Downloading…", "Tekrar dene": "Try again",
    # commands
    "Tek cümleyle birkaç iş yaptır ya da bir işi her gün aynı saatte kendiliğinden yaptır.":
        "Do several things with one sentence, or have something done by itself at the same time every day.",
    "Komutlarım": "My commands", "Yeni komut": "New command", "Örneğin: oyun modu": "For example: game mode",
    "Örneğin: Oyun modu açık, iyi eğlenceler!": "For example: Game mode on, have fun!", "Kaydet": "Save",
    "Vazgeç": "Cancel", "Rutinler": "Routines", "Söyleyince": "When I say",
    "Yapılacaklar (her satıra bir tane)": "Steps (one per line)", "Cevap (isteğe bağlı)": "Answer (optional)",
    "Her adım, Hexora'ya söyleyebileceğin bir cümle ya da bir web adresi.":
        "Each step is a sentence you could say to Hexora, or a web address.",
    "Dene": "Try", "Bir cümle ve en az bir adım yaz.": "Write a sentence and at least one step.",
    "Henüz komutun yok.": "No commands yet.", "Henüz rutinin yok.": "No routines yet.",
    "Komut kaydedildi.": "Command saved.",
    # calendar
    "“Yarın saat 3'te dişçi randevusu ekle” de; “Bugün neyim var” diye sor.":
        "Say “add a dentist appointment tomorrow at 3”; ask “what do I have today”.",
    "Takvim bağlantıları": "Calendar links", "Ekle": "Add", "Google Takvim'e de ekle": "Also add to Google Calendar",
    "Yeni etkinlikte Google Takvim, bilgileri doldurulmuş olarak açılır; Kaydet'e basman yeter.":
        "For a new event Google Calendar opens already filled in; just press Save.",
    "Bağlı takvim": "Linked calendar", "Kaldır": "Remove", "Takvim bağlandı.": "Calendar linked.",
    "Önümüzdeki 7 günde bir şey yok.": "Nothing in the next 7 days.", "Tüm gün": "All day",
    "Bu bir takvim bağlantısına benzemiyor.": "That doesn't look like a calendar link.",
    # fixes
    "Hexora bir kelimeyi hep yanlış duyuyorsa, doğrusunu bir kez öğret.":
        "If Hexora always mishears a word, teach it the right one once.",
    "Duyduğu: kuzu muzu": "Heard: kuzu muzu", "Doğrusu: kuzu kuzu": "Meant: kuzu kuzu", "Öğret": "Teach",
    "Öğrendim.": "Learned.", "Henüz düzeltme yok.": "No corrections yet.", "İki kutuyu da doldur.": "Fill in both boxes.",
    "İpucu: Konuşma sayfasında yanlış anlaşılan bir cümleyi kopyalayıp buraya yapıştırabilirsin.":
        "Tip: copy a misheard sentence from the Conversation page and paste it here.",
    # stats
    "Hexora'yı nasıl kullandığın; sadece bu bilgisayarda tutulur.": "How you use Hexora; kept only on this computer.",
    "Günlük komut sayısı": "Commands per day", "En çok kullandıkların": "Most used",
    # AI
    "Hexora'nın bilmediği sorular, sohbet ve “panodakini özetle / düzelt / cevap yaz” için.":
        "For questions Hexora doesn't know, chatting, and “summarize / fix / reply to the clipboard”.",
    "Bu bilgisayarda · ücretsiz": "On this PC · free", "Gemini · kendi anahtarın": "Gemini · your key",
    "Kapalı": "Off", "Bu bilgisayarda": "On this computer", "Kur ve hazırla": "Install and prepare",
    "Başka bir model…": "Another model…", "Gemini API anahtarı": "Gemini API key",
    "Ücretsiz anahtar al": "Get a free key", "Kendi anahtarınla": "With your own key",
    "Daha akıllı cevaplar, internet gerekir. Anahtar yalnızca bu bilgisayarda, ayarlar klasöründe durur.":
        "Smarter answers, needs internet. The key stays on this computer, in the settings folder.",
    "Nerede çalışsın": "Where it runs", "Model boyutu": "Model size", "Ollama'daki modellerin": "Your Ollama models",
    "Ollama'ya kendin indirdiğin başka bir modeli (örneğin qwen3 ya da llama3.2) kullanmak için.":
        "To use another model you pulled into Ollama yourself (for example qwen3 or llama3.2).",
    "Model bir kez iner, sonra internetsiz çalışır. Sorular bu bilgisayardan çıkmaz. Programı başkalarına verdiğinde herkes kendi bilgisayarında kurar; kimsenin anahtarı gerekmez.":
        "The model downloads once, then works offline. Questions never leave this computer. When you give the program to others, everyone sets it up on their own computer; nobody needs a key.",
    "Ollama'da model yok ya da Ollama çalışmıyor": "No models in Ollama, or Ollama isn't running",
    "Yapay zeka hazır. Artık her şeyi sorabilirsin.": "AI is ready. Ask anything now.",
    "Belgelerim": "My documents",
    "Seçtiğin klasörlerdeki Word, Excel, PowerPoint, PDF ve metin dosyalarını okur; “kira sözleşmemde depozito ne kadar” gibi soruları onlardan cevaplar. Hiçbir şey bilgisayardan çıkmaz.":
        "Reads the Word, Excel, PowerPoint, PDF and text files in the folders you pick, and answers questions like “how much is the deposit in my lease” from them. Nothing leaves the computer.",
    "Klasör ekle": "Add folder", "Yeniden tara": "Rescan", "Henüz klasör yok.": "No folders yet.",
    # phone
    "Telefonundan konuş ya da yaz; işi bilgisayar yapar, cevabı telefon söyler.":
        "Speak or type on your phone; the computer does the work, the phone says the answer.",
    "Güvenlik duvarına izin ver": "Allow through firewall", "Yeni kod": "New code", "Başka adres dene": "Try another address",
    "Güvenlik duvarı izni eklendi. Kodu tekrar okut.": "Firewall rule added. Scan the code again.",
    "Windows izni eklemedi.": "Windows didn't add the rule.",
    # voice
    "Dinleme": "Listening", "“Hey …” deyince dinle": "Listen when I say “Hey …”",
    "Sadece “hey” ile birlikte, net söylenince açılır; tek kelime, gürültü ya da başka konuşmalar açmaz.":
        "Only wakes on a clear “hey” plus the name; a single word, noise or other talk won't wake it.",
    "Uyanma hassasiyeti": "Wake sensitivity", "Sıkı": "Strict", "Normal": "Normal", "Kolay": "Easy",
    "Kendiliğinden açılıyorsa Sıkı'yı, seni zor duyuyorsa Kolay'ı seç.":
        "Pick Strict if it wakes by itself, Easy if it hardly hears you.",
    "Cevaptan sonra dinlemeye devam et": "Keep listening after answering",
    "Cevabın ardından 5 saniye daha dinler; yeniden “Hey Hexora” demeden devam edebilirsin.":
        "Listens 5 more seconds after an answer; carry on without saying “Hey Hexora” again.",
    "Tanıma kalitesi": "Recognition quality", "Hızlı": "Fast", "Daha iyi": "Better", "En iyi": "Best",
    "Hızlı: 35 MB, anında. Daha iyi: Whisper, 150 MB. En iyi: Whisper, 480 MB, biraz daha yavaş. Hepsi bu bilgisayarda çalışır.":
        "Fast: 35 MB, instant. Better: Whisper, 150 MB. Best: Whisper, 480 MB, a bit slower. All run on this computer.",
    "Konuşma kısayolu": "Talk shortcut", "Her programda çalışır. Değiştirmek için tuşlara tıkla.":
        "Works in every program. Click the keys to change it.",
    "Tuşlara bas…": "Press keys…", "Mikrofon": "Microphone", "Windows varsayılanı": "Windows default",
    "Hexora'nın sesi": "Hexora's voice", "Ses motoru": "Voice engine", "Doğal ses": "Natural voice",
    "Windows sesi": "Windows voice",
    "Doğal ses: Microsoft'un Türkçe sesleri, ücretsiz, internet gerekir. Windows sesi: internetsiz çalışır. ElevenLabs: kendi hesabınla.":
        "Natural voice: Microsoft's neural voices, free, needs internet. Windows voice: works offline. ElevenLabs: with your own account.",
    "Kadın ya da erkek sesi.": "Female or male voice.", "Emel": "Ava", "Ahmet": "Andrew",
    "Konuşma hızı": "Speaking rate", "Yavaş": "Slow", "ElevenLabs API anahtarı": "ElevenLabs API key",
    "Ses seç": "Pick a voice",
    "Anahtarın yalnızca bu bilgisayarda, ayarlar klasöründe durur; hiçbir yere yüklenmez.":
        "Your key stays on this computer, in the settings folder; it is never uploaded.",
    "Sesi dinle": "Hear the voice", "Küçük sesler": "Little sounds",
    "Dinlemeye başlarken ve bitirince kısa bir sinyal.": "A short tone when listening starts and ends.",
    "Görünüm": "Appearance", "Altta": "Bottom", "Üstte": "Top", "Sağ altta": "Bottom right",
    "Ekranda küçük kutu": "Small box on screen", "Dinlerken ve cevap verirken.": "While listening and answering.",
    "Çubuklar": "Bars", "Dalga": "Wave", "Noktalar": "Dots", "Ses göstergesi": "Level meter",
    "Sesini gösteren şeridin biçimi.": "The shape of the strip that shows your voice.",
    "Önce ElevenLabs anahtarını yaz.": "Enter your ElevenLabs key first.",
    "Önizleme": "Preview", "Kutu burada görünecek.": "The box will appear here.",
    "Kendi sesim": "My own voice", "Sesimi kopyala": "Clone my voice",
    "Bir dakika kadar kendi sesinle konuş; ElevenLabs bundan sana benzeyen bir ses yapar ve Hexora onunla konuşur. ElevenLabs'in ücretli bir planı gerekir.":
        "Talk for about a minute in your own voice; ElevenLabs makes a voice like yours and Hexora speaks with it. Needs a paid ElevenLabs plan.",
    "Kaydet ve kopyala": "Record and clone", "Dosyadan": "From files",
    # settings
    "Adın": "Your name", "Hexora sana adınla seslenir.": "Hexora calls you by your name.", "Şehrin": "Your city",
    "Hava durumu için.": "For the weather.", "Konuşma tarzı": "Speaking style",
    "Hexora'nın cevaplarının havası.": "The mood of Hexora's answers.", "Ciddi": "Formal", "Kanka": "Buddy",
    "Tema": "Theme", "Sistem": "System", "Koyu": "Dark", "Açık": "Light", "Windows ile başlat": "Start with Windows",
    "Hexora görev çubuğunda seni dinleyerek bekler.": "Hexora waits in the taskbar, listening for you.",
    "Kapatınca çalışmaya devam et": "Keep running when closed",
    "Pencereyi kapatsan da Hexora görev çubuğundan dinlemeye devam eder.":
        "Even if you close the window, Hexora keeps listening from the taskbar.",
    "Konuşma geçmişi": "Conversation history",
    "Son 50 konuşma yalnızca bu bilgisayarda saklanır.": "The last 50 conversations are kept only on this computer.",
    "Kapat": "Quit", "Dinlemeyi durdurur ve Hexora'dan çıkar.": "Stops listening and quits Hexora.",
    "Gizlilik": "Privacy", "Sesin bilgisayarından çıkmaz": "Your voice never leaves your computer",
    "Konuşma tanıma bu bilgisayarda çalışır. İnternete yalnızca hava, kur, haber, maç, çeviri ve Vikipedi sorularında, doğal ses seçiliyse cevabı seslendirmek için ve Gemini anahtarı girdiysen bilmediği sorularda çıkılır. Telefon bilgisayarla kendi Wi-Fi'ın üzerinden, şifreli konuşur.":
        "Speech recognition runs on this computer. Hexora goes online only for weather, currency, news, scores, translation and Wikipedia, to voice answers if the natural voice is chosen, and for unknown questions if you entered a Gemini key. The phone talks to the computer over your own Wi-Fi, encrypted.",
    "Hakkında": "About", "Orhan Doğan Kaplan yaptı.": "Made by Orhan Doğan Kaplan.",
    "Geçmiş temizlendi.": "History cleared.", "Hexora'yı göster": "Show Hexora",
    "Dil": "Language", "Pencere, konuşma ve Hexora'nın sesi.": "The window, speech and Hexora's voice.",
    "Güncellemeler": "Updates", "Güncellemeleri denetle": "Check for updates",
    "Kendiliğinden denetle": "Check automatically", "Günde bir kez GitHub'daki yeni sürüme bakar.":
        "Looks for a new version on GitHub once a day.",
    "Güncel": "Up to date", "Güncelle": "Update", "Kurulumu yeniden başlat": "Run setup again",
    "Kurulum sihirbazı": "Setup wizard", "Adını, şehrini, mikrofonu ve yapay zekayı baştan ayarla.":
        "Set your name, city, microphone and AI again.",
    # smart home and contacts
    "Işıklarını, prizlerini ve klimanı sesle yönet; WhatsApp ve e-posta taslakları hazırlat.":
        "Control your lights, plugs and AC by voice; have WhatsApp and e-mail drafts prepared.",
    "Akıllı ev": "Smart home", "Bridge'i bul": "Find bridge", "Eşleştir": "Pair",
    "Philips Hue": "Philips Hue", "Home Assistant": "Home Assistant",
    "Bridge'in üstündeki yuvarlak düğmeye bas, sonra 30 saniye içinde Eşleştir'e tıkla.":
        "Press the round button on the bridge, then click Pair within 30 seconds.",
    "Tuya, Xiaomi, IKEA, Shelly ve diğerleri Home Assistant üzerinden. Profilinden “Uzun ömürlü erişim jetonu” oluştur ve buraya yapıştır.":
        "Tuya, Xiaomi, IKEA, Shelly and others through Home Assistant. Create a “Long-lived access token” in your profile and paste it here.",
    "Adres, örn. http://homeassistant.local:8123": "Address, e.g. http://homeassistant.local:8123",
    "Erişim jetonu": "Access token", "Cihazlar": "Devices", "Yenile": "Refresh",
    "Henüz cihaz yok.": "No devices yet.", "Kişiler": "Contacts",
    "“Anneme geliyorum yaz” ya da “Ahmet'e mail at: rapor hazır” de. Hexora mesajı hazırlar, göndermek için sen onaylarsın.":
        "Say “text Mom I'm coming” or “email Ahmet: report is ready”. Hexora prepares the message, you confirm to send it.",
    "Ad, örn. Annem": "Name, e.g. Mom", "Telefon, örn. 0532 …": "Phone, e.g. +1 555 …", "E-posta": "E-mail",
    "Henüz kişi yok.": "No contacts yet.", "Kişi eklendi.": "Contact added.",
    # wizard
    "Hexora'ya hoş geldin": "Welcome to Hexora", "Başla": "Start", "İleri": "Next", "Geri": "Back", "Atla": "Skip",
    "Bitir": "Finish", "Model indirilemedi: ": "Couldn't download the model: ",
    "Mikrofon açılamadı: ": "Couldn't open the microphone: ", "Yapay zeka hazırlanamadı: ": "Couldn't prepare the AI: ",
    "Telefon bağlantısı başlatılamadı: ": "Couldn't start the phone link: ", "ElevenLabs'e ulaşamadım: ": "Couldn't reach ElevenLabs: ",
    "Gelişmiş model hazırlanamadı, hızlı tanımaya döndüm: ": "Couldn't prepare the better model, back to fast recognition: ",
    "Aç": "On", "telefondan": "from phone", "yazıyla": "typed", "Kişi eklendi.": "Contact added.", "Gelişmiş tanıma hazır.": "Better recognition ready.", "Seni tanıyayım": "Let me get to know you", "Mikrofon testi": "Microphone test",
    "Konuşma modeli": "Speech model", "“Hey Hexora” dene": "Try “Hey Hexora”", "Hazırsın": "You're all set",
}
