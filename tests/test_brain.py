import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hexora import brain, turkish as tr  # noqa: E402

NOW = dt.datetime(2026, 12, 10, 11, 0)


class FakeDev:
    def __init__(self):
        self.log = []
        self.vol = 50
        self.bright = 60
        self.playing = "Tarkan - Kuzu Kuzu"
        self.clip = "merhaba dünya nasılsın"
        self.apps = ["spotify", "google chrome", "discord", "whatsapp", "visual studio code", "steam", "word",
                     "excel", "obs studio", "github desktop"]

    def app_names(self): return list(self.apps)
    def app_title(self, a): return {"google chrome": "Chrome"}.get(a, a.title())
    def open_app(self, a): self.log.append(("open", a)); return True
    def close_app(self, a): self.log.append(("close", a)); return 1
    def close_window(self): self.log.append(("closewin",)); return True
    def open_url(self, u): self.log.append(("url", u)); return True
    def mute(self, on): self.log.append(("mute", on))
    def set_volume(self, v): self.vol = v; self.log.append(("vol", v))
    def change_volume(self, d): self.vol = max(0, min(100, self.vol + d)); self.log.append(("vol", self.vol)); return self.vol
    def get_volume(self): return self.vol
    def get_brightness(self): return self.bright
    def set_brightness(self, v): self.bright = v; self.log.append(("bright", v)); return True
    def now_playing(self): return self.playing
    def media(self, c): self.log.append(("media", c))
    def screenshot(self): self.log.append(("shot",)); return "C:/x.png"
    def show_desktop(self): self.log.append(("desktop",))
    def lock(self): self.log.append(("lock",))
    def sleep(self): self.log.append(("sleep",))
    def shutdown_in(self, s, r=False): self.log.append(("shutdown", s, r))
    def cancel_shutdown(self): self.log.append(("cancel",))
    def clipboard_text(self): return self.clip
    def type_text(self, t): self.log.append(("type", t))
    def rate(self, a, b): return {("USD", "TRY"): 42.5, ("EUR", "TRY"): 49.0, ("USD", "EUR"): 0.87}.get((a, b))
    def weather(self, city):
        return {"name": city, "now": {"temp": 12.3, "code": 3}, "today": {"max": 14, "min": 8, "code": 61, "rain": 70},
                "tomorrow": {"max": 11, "min": 5, "code": 71, "rain": 40}}
    def wiki(self, t): self.log.append(("wiki", t)); return f"{t} çok önemli biridir."
    def saved(self): pass
    # second set
    def play_song(self, q): self.log.append(("song", q)); return True
    def snap(self, app, how): self.log.append(("snap", app, how)); return True
    def focus(self, app): self.log.append(("focus", app)); return True
    def open_folder(self, k): self.log.append(("folder", k)); return True
    def open_path(self, p): self.log.append(("openpath", p)); return True
    def find_file(self, name="", exts=(), folder=None, between=None):
        self.log.append(("find", name, tuple(exts), folder, bool(between)))
        return {"path": "C:/x/rapor.pdf", "name": "rapor.pdf", "folder": "Downloads", "mtime": 0}
    def add_to_google_calendar(self, title, when): self.log.append(("gcal", title, when)); return True
    def ics_events(self, urls, day): return []
    def news(self, n=5): return ["Birinci haber", "İkinci haber"]
    def score(self, team): self.log.append(("score", team)); return f"Maç bitti: {team} 2 - 1 Rakip."
    def translate(self, text, target): self.log.append(("tr", text, target)); return "hello" if target == "en" else "merhaba"
    def system_info(self):
        return {"cpu": 12, "ram": 63, "ram_free": 5.9, "disk_free": 210.0,
                "battery": {"percent": 81, "plugged": False, "left": 7200}, "top": [{"name": "chrome", "mem": 1}]}
    def speed_test(self): return {"mbps": 94.2, "ping": 18}
    def radio(self, kind, on): self.log.append(("radio", kind, on)); return True
    def dark_mode(self, on): self.log.append(("dark", on)); return True
    def open_settings(self, which): self.log.append(("settings", which)); return True
    def gemini(self, key, model, text, name, persona): self.log.append(("gemini", text)); return "Gemini cevabı."
    def local_chat(self, tag, name, persona, history, text, image=None, agent=True):
        self.log.append(("local", tag, len(history), text, image))
        if tag == "yok":
            return None
        if tag == "ajan":
            return "Hemen.\nKOMUT: spotify aç\nKOMUT: sesi yüzde 20 yap\nKOMUT: bilgisayarı kapat"
        return "Yerel cevap."
    def read_text(self, path): return "Kira 10.000 TL. Depozito iki kira."
    def home_devices(self):
        return [{"id": "hue:g:1", "name": "Salon", "kind": "room", "system": "hue"},
                {"id": "hue:g:2", "name": "Yatak odası", "kind": "room", "system": "hue"},
                {"id": "ha:switch.kahve", "name": "Kahve makinesi prizi", "kind": "switch", "system": "ha"},
                {"id": "ha:climate.klima", "name": "Klima", "kind": "climate", "system": "ha"}]
    def home_set(self, ids, on=None, bri=None, color=None, temp=None):
        self.log.append(("home", tuple(ids), on, bri, color, temp)); return len(ids)
    def draft_whatsapp(self, phone, text): self.log.append(("wa", phone, text)); return True
    def draft_mail(self, addr, text): self.log.append(("mail", addr, text)); return True


class TurkishTest(unittest.TestCase):
    def test_fold_and_numbers(self):
        self.assertEqual(tr.fold("Spotify'ı AÇ!"), "spotify'i ac")
        self.assertEqual(tr.fold("İSTANBUL ILIK"), "istanbul ilik")
        self.assertEqual(tr.words_to_digits(tr.fold("sesi yüzde otuz beş yap")), "sesi yuzde 35 yap")
        self.assertEqual(tr.words_to_digits("iki bucuk saat"), "2.5 saat")
        self.assertEqual(tr.words_to_digits(tr.fold("yarın dokuzda")), "yarin 9'da")
        self.assertEqual(tr.words_to_digits(tr.fold("saat on beş otuzda")), "saat 15:30'da")
        self.assertEqual(tr.words_to_digits(tr.fold("bin dokuz yüz seksen bir")), "1981")

    def test_times(self):
        self.assertEqual(tr.duration("10 dakika sonra")[0], 600)
        self.assertEqual(tr.duration("1 saat 30 dakika")[0], 5400)
        self.assertEqual(tr.clock("yarin 9'da", NOW)[0], dt.datetime(2026, 12, 11, 9, 0))
        self.assertEqual(tr.clock("aksam 8'de", NOW)[0], dt.datetime(2026, 12, 10, 20, 0))
        self.assertEqual(tr.clock("saat 3'te", NOW)[0], dt.datetime(2026, 12, 10, 15, 0))
        self.assertEqual(tr.clock("saat 10'da", NOW)[0], dt.datetime(2026, 12, 10, 22, 0))


class BrainTest(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDev()
        self.store = {}
        self.b = brain.Brain(self.dev, self.store, now=lambda: NOW)

    def ask(self, text):
        return self.b.ask(text)

    def test_open_apps_as_spoken(self):
        for said, app in (("Spotify'ı aç", "spotify"), ("spotifyı aç", "spotify"), ("spotifay aç", "spotify"),
                          ("kromu açar mısın", "google chrome"), ("Discord'u başlat", "discord"),
                          ("vatsap aç", "whatsapp"), ("hey hexora vs kodu aç", "visual studio code"),
                          ("not defterini aç", "notepad"), ("hesap makinesini aç", "calculator")):
            self.dev.log.clear()
            r = self.ask(said)
            self.assertTrue(r.ok, (said, r.text))
            self.assertIn(("open", app), self.dev.log, said)

    def test_sites_and_search(self):
        r = self.ask("YouTube'u aç")
        self.assertIn(("url", "https://www.youtube.com"), self.dev.log, r.text)
        self.dev.log.clear()
        self.ask("youtube'da kedi videoları aç")
        self.assertTrue(self.dev.log[0][1].startswith("https://www.youtube.com/results?search_query=kedi"))
        self.dev.log.clear()
        self.ask("google'da en iyi pizza ara")
        self.assertIn("google.com/search?q=en%20iyi%20pizza", self.dev.log[0][1])

    def test_close(self):
        self.ask("chrome'u kapat")
        self.assertIn(("close", "google chrome"), self.dev.log)
        self.dev.log.clear()
        self.ask("bu pencereyi kapat")
        self.assertIn(("closewin",), self.dev.log)

    def test_volume(self):
        self.ask("sesi yüzde otuz yap")
        self.assertEqual(self.dev.vol, 30)
        self.ask("sesi biraz aç")
        self.assertEqual(self.dev.vol, 40)
        self.ask("sesi kıs")
        self.assertEqual(self.dev.vol, 30)
        self.ask("sesi kapat")
        self.assertIn(("mute", True), self.dev.log)
        self.ask("sesi aç")
        self.assertIn(("mute", False), self.dev.log)
        self.ask("sustur")
        self.assertEqual(self.dev.log[-1], ("mute", True))

    def test_media(self):
        self.ask("şarkıyı geç")
        self.assertEqual(self.dev.log[-1], ("media", "next"))
        self.ask("önceki şarkı")
        self.assertEqual(self.dev.log[-1], ("media", "prev"))
        self.ask("müziği durdur")
        self.assertEqual(self.dev.log[-1], ("media", "pause"))
        self.ask("devam et")
        self.assertEqual(self.dev.log[-1], ("media", "play"))
        self.assertIn("Tarkan", self.ask("bu şarkı ne").text)

    def test_brightness_and_screen(self):
        self.ask("parlaklığı yüzde seksen yap")
        self.assertEqual(self.dev.bright, 80)
        self.ask("ekran görüntüsü al")
        self.assertIn(("shot",), self.dev.log)
        self.ask("masaüstünü göster")
        self.assertIn(("desktop",), self.dev.log)

    def test_power_is_careful(self):
        self.ask("bilgisayarı kilitle")
        self.assertIn(("lock",), self.dev.log)
        r = self.ask("bilgisayarı kapat")
        self.assertIn(("shutdown", 60, False), self.dev.log)  # a minute to change your mind
        self.assertIn("iptal", r.text)
        self.ask("30 dakika sonra bilgisayarı kapat")
        self.assertIn(("shutdown", 1800, False), self.dev.log)
        self.ask("kapatmayı iptal et")
        self.assertIn(("cancel",), self.dev.log)

    def test_timer_and_reminders(self):
        r = self.ask("on dakikalık zamanlayıcı kur")
        self.assertIn("10 dakika", r.text)
        r = self.ask("yarın dokuzda Ahmet'i aramayı hatırlat")
        self.assertIn("yarın 09:00", r.text)
        self.assertIn("Ahmet'i aramayı", r.text)
        r = self.ask("yirmi dakika sonra çayı hatırlat")
        self.assertIn("çayı", r.text)
        self.assertEqual(len(self.store["timers"]), 3)
        r = self.ask("hatırlatıcılarımı oku")
        self.assertIn("3 hatırlatıcın", r.text)
        self.b.now = lambda: NOW + dt.timedelta(minutes=11)
        due = self.b.due()
        self.assertEqual([d["label"] for d in due], ["Zamanlayıcı"])
        self.assertEqual(len(self.store["timers"]), 2)

    def test_notes(self):
        self.ask("not al: süt, ekmek ve yumurta al")
        r = self.ask("notlarımı oku")
        self.assertIn("süt, ekmek ve yumurta al", r.text)
        self.ask("notları sil")
        self.assertEqual(self.store["notes"], [])

    def test_math_and_money(self):
        self.assertEqual(self.ask("on beş çarpı yirmi üç kaç").text, "345.")
        self.assertEqual(self.ask("100 bölü 8").text, "12,5.")
        self.assertEqual(self.ask("200'ün yüzde 18'i kaç").text, "36.")
        self.assertIn("425", self.ask("10 dolar kaç lira").text)
        self.assertIn("42,5", self.ask("dolar kaç").text)
        self.assertIn("49", self.ask("euro ne kadar").text)

    def test_world(self):
        r = self.ask("hava nasıl")
        self.assertIn("12 derece", r.text)
        r = self.ask("Ankara'da yarın hava nasıl")
        self.assertIn("Ankara", r.text)
        self.assertIn("Yarın", r.text)
        r = self.ask("Atatürk kimdir")
        self.assertIn(("wiki", "Atatürk"), self.dev.log)
        self.assertIn(":", self.ask("saat kaç").text)
        self.assertIn("2026", self.ask("bugün günlerden ne").text)

    def test_talk_and_unknown(self):
        self.assertTrue(self.ask("merhaba").ok)
        self.assertTrue(self.ask("teşekkürler").ok)
        self.assertTrue(self.ask("fıkra anlat").ok)
        self.assertTrue(self.ask("neler yapabilirsin").text)
        self.store["ai"] = "off"
        self.assertFalse(self.ask("bulutların rengi mor olsa").ok)

    def test_dictation_and_clipboard(self):
        self.ask("yaz: Yarın görüşürüz, iyi akşamlar!")
        self.assertIn(("type", "Yarın görüşürüz, iyi akşamlar!"), self.dev.log)
        self.assertIn("merhaba", self.ask("panoyu oku").text)

    def test_custom_commands(self):
        self.store["custom"] = [{"say": "iş modu", "do": ["spotify aç", "discord aç", "sesi yüzde 20 yap"],
                                 "answer": "İş modu açık, kolay gelsin."}]
        r = self.ask("iş modu")
        self.assertEqual(r.text, "İş modu açık, kolay gelsin.")
        self.assertIn(("open", "spotify"), self.dev.log)
        self.assertIn(("open", "discord"), self.dev.log)
        self.assertEqual(self.dev.vol, 20)


class MoreSkillsTest(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDev()
        self.store = {}
        self.b = brain.Brain(self.dev, self.store, now=lambda: NOW)

    def ask(self, text):
        return self.b.ask(text)

    def test_chain_and_follow_on(self):
        r = self.ask("Spotify'ı aç ve sesi yüzde otuz yap")
        self.assertIn(("open", "spotify"), self.dev.log)
        self.assertEqual(self.dev.vol, 30)
        self.assertIn("Spotify", r.text)
        self.ask("sesi biraz aç")
        self.assertEqual(self.dev.vol, 40)
        self.ask("biraz daha")
        self.assertEqual(self.dev.vol, 50)
        self.ask("sesi kıs")
        self.ask("biraz daha")
        self.assertEqual(self.dev.vol, 30)
        # a note with 've' in it stays one note
        self.ask("not al: süt ve ekmek")
        self.assertEqual(len(self.store["notes"]), 1)

    def test_corrections(self):
        self.store["fixes"] = [{"heard": "spot if ay", "meant": "spotify"}]
        self.ask("spot if ay aç")
        self.assertIn(("open", "spotify"), self.dev.log)

    def test_music_and_windows(self):
        self.ask("Tarkan'dan Şımarık çal")
        self.assertTrue(any(x[0] == "song" and "Şımarık" in x[1] for x in self.dev.log), self.dev.log)
        self.ask("chrome'u sola yasla")
        self.assertIn(("snap", "google chrome", "left"), self.dev.log)
        self.ask("Discord'a geç")
        self.assertIn(("focus", "discord"), self.dev.log)
        self.ask("pencereyi büyüt")
        self.assertIn(("snap", None, "max"), self.dev.log)
        self.dev.log.clear()
        self.ask("şarkıyı geç")
        self.assertEqual(self.dev.log[-1], ("media", "next"))
        self.ask("spotify aç")
        self.assertIn(("open", "spotify"), self.dev.log)

    def test_files(self):
        self.ask("dünkü pdf'i aç")
        f = [x for x in self.dev.log if x[0] == "find"][-1]
        self.assertEqual(f[2], (".pdf",))
        self.assertTrue(f[4])
        self.assertIn(("openpath", "C:/x/rapor.pdf"), self.dev.log)
        self.ask("indirilenler klasörünü aç")
        self.assertIn(("folder", "downloads"), self.dev.log)
        self.ask("indirilenlerdeki son dosyayı aç")
        f = [x for x in self.dev.log if x[0] == "find"][-1]
        self.assertEqual(f[3], "downloads")
        self.ask("dosya gezginini aç")
        self.assertIn(("open", "explorer"), self.dev.log)

    def test_calendar_and_routines(self):
        r = self.ask("yarın saat üçte dişçi randevusu ekle")
        self.assertIn("yarın 15:00", r.text)
        self.assertEqual(self.store["events"][0]["title"].lower(), "dişçi randevusu")
        self.assertTrue(any(x[0] == "gcal" for x in self.dev.log))
        r = self.ask("yarın neyim var")
        self.assertIn("dişçi", r.text.lower())
        r = self.ask("her sabah dokuzda iş modunu aç")
        self.assertIn("09:00", r.text)
        self.assertEqual(self.store["routines"][0]["say"], "is modu")
        self.b.now = lambda: NOW.replace(day=11, hour=9, minute=0)
        self.assertEqual(self.b.due_routines(), ["is modu"])
        self.assertEqual(self.b.due_routines(), [])  # once a day
        r = self.ask("hafta içi her gün akşam 7'de bilgisayarı kilitle")
        self.assertIsNotNone(r)

    def test_world_more(self):
        self.assertIn("Birinci haber", self.ask("haberleri oku").text)
        self.assertIn("Galatasaray", self.ask("Galatasaray maçı kaç kaç").text)
        r = self.ask("kapı İngilizce ne demek")
        self.assertIn(("tr", "kapı", "en"), self.dev.log)
        self.assertIn("hello", r.text)
        self.assertEqual(self.ask("5 mil kaç kilometre").text, "5 mil 8,05 kilometre.")
        self.assertEqual(self.ask("100 fahrenhayt kaç derece").text, "100 fahrenhayt 37,78 derece.")
        self.assertEqual(self.ask("2 kilo kaç gram").text, "2 kilo 2.000 gram.")
        r = self.ask("günaydın")
        self.assertIn("Bugün", r.text)

    def test_system(self):
        self.assertIn("81", self.ask("pil kaç").text)
        self.assertIn("63", self.ask("ram ne durumda").text)
        self.assertIn("chrome", self.ask("bilgisayar neden yavaş").text)
        self.assertIn("94", self.ask("internet hızım ne").text)
        self.ask("wifi'ı kapat")
        self.assertIn(("radio", "wifi", False), self.dev.log)
        self.ask("bluetooth aç")
        self.assertIn(("radio", "bluetooth", True), self.dev.log)
        self.ask("karanlık modu aç")
        self.assertIn(("dark", True), self.dev.log)
        self.ask("gece ışığını aç")
        self.assertIn(("settings", "nightlight"), self.dev.log)
        r = self.ask("ekranda ne var")
        self.assertIn("image", r.data)

    def test_persona_stats_and_ai(self):
        self.store["persona"] = "kanka"
        self.store["ai"] = "off"
        self.assertIn("kanka", self.ask("bulutlar neden mor").text.lower())
        self.ask("saat kaç")
        self.assertEqual(self.store["stats"]["clock"], 1)
        self.store["ai"] = "off"
        self.assertIn("kanka", self.ask("bulutlar neden mor").text.lower())
        self.store["ai"] = "local"
        self.store["local_model"] = "gemma3:4b"
        self.assertEqual(self.ask("bulutlar neden mor").text, "Yerel cevap.")
        self.ask("peki neden")  # the second question carries the first one with it
        self.assertEqual(self.dev.log[-1][2], 2)
        self.store["local_model"] = "yok"   # not installed: Hexora's own answer, no crash
        self.assertFalse(self.ask("bulutlar neden mor").ok)
        self.store["ai"] = "gemini"
        self.store["gemini_key"] = "x"
        r = self.ask("bulutlar neden mor")
        self.assertEqual(r.text, "Gemini cevabı.")
        r = self.ask("panodakini özetle")
        self.assertIn("Gemini", r.text)


class HomeAndMessagesTest(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDev()
        self.store = {"ai": "off", "contacts": [{"name": "Annem", "phone": "0532 111 22 33"},
                                                {"name": "Ahmet", "phone": "", "email": "ahmet@example.com"},
                                                {"name": "Ayşe", "phone": "+90 555 000 00 00", "email": "a@x.com"}]}
        self.b = brain.Brain(self.dev, self.store, now=lambda: NOW)

    def last(self, kind):
        return [x for x in self.dev.log if x[0] == kind][-1]

    def test_home(self):
        self.b.ask("salon ışıklarını kapat")
        self.assertEqual(self.last("home")[1:3], (("hue:g:1",), False))
        self.b.ask("yatak odası ışığını yüzde 30 yap")
        self.assertEqual(self.last("home")[1], ("hue:g:2",))
        self.assertEqual(self.last("home")[3], 30)
        self.b.ask("ışıkları mavi yap")
        self.assertEqual(self.last("home")[1], ("hue:g:1", "hue:g:2"))
        self.assertEqual(self.last("home")[4], "mavi")
        self.b.ask("kahve makinesi prizini aç")
        self.assertEqual(self.last("home")[1:3], (("ha:switch.kahve",), True))
        self.b.ask("klimayı 22 derece yap")
        self.assertEqual(self.last("home")[5], 22.0)

    def test_messages(self):
        r = self.b.ask("anneme geliyorum yaz")
        self.assertEqual(self.last("wa"), ("wa", "0532 111 22 33", "geliyorum"))
        self.assertIn("Enter", r.text)
        self.b.ask("Ayşe'ye WhatsApp'tan yarın görüşürüz diye yaz")
        self.assertEqual(self.last("wa")[2], "yarın görüşürüz")
        self.b.ask("Ayşe'ye mail at: toplantı 3'te")
        self.assertEqual(self.last("mail")[1:], ("a@x.com", "toplantı 3'te"))
        self.b.ask("Ahmet'e raporu gönderdim yaz")  # no phone: falls back to e-mail
        self.assertEqual(self.last("mail")[1], "ahmet@example.com")
        # not a contact: not a message
        self.dev.log.clear()
        self.b.ask("yaz: merhaba")
        self.assertEqual(self.dev.log[-1][0], "type")


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDev()
        self.store = {"ai": "local", "local_model": "gemma3:4b"}
        self.b = brain.Brain(self.dev, self.store, now=lambda: NOW)

    def test_agent_runs_commands_but_not_dangerous_ones(self):
        self.store["local_model"] = "ajan"
        r = self.b.ask("çalışma ortamımı hazırla")
        self.assertIn(("open", "spotify"), self.dev.log)
        self.assertEqual(self.dev.vol, 20)
        self.assertFalse(any(x[0] == "shutdown" for x in self.dev.log))
        self.assertIn("güvenlik", r.text)

    def test_file_screen_docs(self):
        r = self.b.ask("masaüstündeki rapor dosyasını özetle")
        self.assertTrue(r.text.startswith("rapor.pdf:"), r.text)
        sent = [x for x in self.dev.log if x[0] == "local"][-1]
        self.assertIn("Depozito", sent[3])
        r = self.b.ask("ekrandaki hatayı açıkla")
        sent = [x for x in self.dev.log if x[0] == "local"][-1]
        self.assertEqual(sent[4], "C:/x.png")  # the screenshot went with the question
        import tempfile, zipfile, os
        from hexora.docs import DocIndex, extract_text
        d = tempfile.mkdtemp()
        with zipfile.ZipFile(os.path.join(d, "kira.docx"), "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Kira sözleşmesi. Depozito iki aylık kiradır."
                                            "</w:t></w:r></w:p></w:body></w:document>")
        open(os.path.join(d, "tarif.txt"), "w", encoding="utf-8").write("Menemen için domates ve biber gerekir.")
        self.assertIn("Depozito", extract_text(os.path.join(d, "kira.docx")))
        idx = DocIndex(os.path.join(d, "index.json"))
        done = []
        idx.build([d], done.append)
        import time
        for _ in range(50):
            if done:
                break
            time.sleep(0.05)
        hits = idx.search("depozitom ne kadar")
        self.assertTrue(hits and hits[0][0].endswith("kira.docx"), hits)
        self.b.docs = idx
        r = self.b.ask("belgelerime sor: depozito ne kadar")
        sent = [x for x in self.dev.log if x[0] == "local"][-1]
        self.assertIn("kira.docx", sent[3])


if __name__ == "__main__":
    unittest.main()


class EnglishTest(unittest.TestCase):
    def test_commands(self):
        from hexora.english import to_turkish
        cases = {"Hey Hexora, what time is it?": "saat kaç", "open spotify": "spotify aç",
                 "set volume to 30": "sesi yüzde 30 yap", "set a timer for ten minutes": "10 dakika zamanlayıcı kur",
                 "turn off the living room lights": "salon ışıkları kapat", "take a screenshot": "ekran görüntüsü al",
                 "open my downloads folder": "indirilenler klasörünü aç", "remind me to call mom at 3 pm":
                 "saat 15:00'de call mom hatırlat", "turn on wifi": "wi-fi'ı aç"}
        for en, tr_ in cases.items():
            self.assertEqual(to_turkish(en), tr_, en)
        # unknown sentences go to the translator
        self.assertEqual(to_turkish("why is the sky blue", lambda t, lang: "gökyüzü neden mavi"), "gökyüzü neden mavi")

    def test_brain_understands(self):
        from hexora.english import to_turkish
        dev = FakeDev()
        b = brain.Brain(dev, {"ai": "off"}, now=lambda: NOW)
        b.ask(to_turkish("set volume to 30"))
        self.assertIn(("vol", 30), dev.log)
        b.ask(to_turkish("turn on wifi"))
        self.assertEqual(dev.log[-1], ("radio", "wifi", True))


class UpdateTest(unittest.TestCase):
    def test_versions(self):
        from hexora.update import newer
        self.assertTrue(newer("v3.1.0", "3.0.9"))
        self.assertTrue(newer("3.0.10", "3.0.9"))
        self.assertFalse(newer("v3.0.0", "3.0.0"))
        self.assertFalse(newer("v2.9.9", "3.0.0"))
