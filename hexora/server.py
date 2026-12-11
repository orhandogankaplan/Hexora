"""The phone side: a tiny HTTPS server on your own Wi-Fi.

Phones only give a web page the microphone when the page is secure (https), so Hexora makes its
own certificate the first time it starts (the phone shows a one-time warning about it). A phone
pairs by scanning the QR code; it gets its own random key, of which the PC keeps only a hash.
No Qt or Windows here: the window plugs in through `on_ask`, `on_hear` and `make_audio`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import ssl
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
}
MAX_AUDIO = 16000 * 2 * 15  # 15 s of 16 kHz 16-bit speech


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # phones that refuse the certificate the first time, dropped Wi-Fi...: nothing to report


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class PhoneServer:
    def __init__(self, devices: dict, port: int = 47391, cert: tuple[str, str] | None = None):
        self.devices = devices                  # sha256(token) -> {id, name, paired, seen}
        self.port = port
        self.cert = cert
        self.pair_code = secrets.token_urlsafe(6)
        self.on_ask = lambda text, dev, pc_voice: {"text": "", "ok": False}  # set by the app
        self.on_hear = lambda pcm: ""                              # speech -> text with the PC's recognizer
        self.make_audio = lambda text: None                        # text -> mp3 bytes (or None)
        self.on_link = lambda url, dev: False                      # a link sent from the phone
        self.on_file = lambda path, dev: None                      # a file sent from the phone (saved)
        self.upload_dir = os.path.join(os.path.expanduser("~"), "Downloads", "Hexora")
        self.icons: dict[str, bytes] = {}                          # "/icon-180.png" -> PNG
        self.images: dict[str, tuple[float, bytes]] = {}
        self.on_devices = lambda: None
        self.state = {"v": 0, "name": "PC", "events": []}
        self._audio: dict[str, tuple[float, bytes]] = {}
        self._cond = threading.Condition()
        self._fails: list[float] = []
        self._httpd: ThreadingHTTPServer | None = None
        self.secure = False

    # ---------------------------------------------------------------- lifecycle
    def start(self) -> int:
        handler = self._handler()
        last = None
        for port in (self.port, self.port + 1, self.port + 2, 0):
            try:
                self._httpd = QuietServer(("0.0.0.0", port), handler)
                break
            except OSError as e:
                last = e
        else:
            raise last  # type: ignore[misc]
        self._httpd.daemon_threads = True
        if self.cert:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(*self.cert)
            # the handshake happens in each request's own thread, so a slow phone never blocks the rest
            self._httpd.socket = ctx.wrap_socket(self._httpd.socket, server_side=True, do_handshake_on_connect=False)
            self.secure = True
        self.port = self._httpd.server_address[1]
        threading.Thread(target=self._httpd.serve_forever, daemon=True, name="hexora-http").start()
        return self.port

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        with self._cond:
            self._cond.notify_all()

    def url(self, ip: str, pair: bool = True) -> str:
        scheme = "https" if self.secure else "http"
        return f"{scheme}://{ip}:{self.port}/" + (f"#k={self.pair_code}" if pair else "")

    def new_pair_code(self) -> str:
        self.pair_code = secrets.token_urlsafe(6)
        return self.pair_code

    # ---------------------------------------------------------------- state
    def set_state(self, **kw) -> None:
        with self._cond:
            self.state.update(kw)
            self.state["v"] += 1
            self._cond.notify_all()

    def event(self, kind: str, text: str, who: str = "hexora", audio: bool = False) -> None:
        """Something every phone should see (a reminder going off, a conversation on the PC)."""
        with self._cond:
            ev = {"id": self.state["v"] + 1, "kind": kind, "text": text, "who": who, "t": time.time()}
            if audio:
                ev["audio"] = self.audio_url(text)
            self.state["events"] = (self.state["events"] + [ev])[-40:]
            self.state["v"] += 1
            self._cond.notify_all()

    def image_url(self, jpeg: bytes) -> str:
        key = secrets.token_urlsafe(8)
        now = time.time()
        self.images = {k: v for k, v in self.images.items() if now - v[0] < 600}
        self.images[key] = (now, jpeg)
        return f"/api/img/{key}"

    def audio_url(self, text: str) -> str:
        """A link the phone can play; the mp3 is made only when the phone asks for it."""
        key = secrets.token_urlsafe(8)
        now = time.time()
        self._audio = {k: v for k, v in self._audio.items() if now - v[0] < 300}
        self._audio[key] = (now, text.encode())
        return f"/api/say/{key}"

    def wait_state(self, since: int, timeout: float) -> dict:
        end = time.time() + timeout
        with self._cond:
            while self.state["v"] == since and self._httpd is not None:
                left = end - time.time()
                if left <= 0:
                    break
                self._cond.wait(left)
            return dict(self.state)

    # ---------------------------------------------------------------- phones
    def pair(self, code: str, name: str) -> dict | None:
        now = time.time()
        self._fails = [t for t in self._fails if now - t < 60]
        if len(self._fails) >= 10:
            return {"error": "busy"}
        if not code or not secrets.compare_digest(code, self.pair_code):
            self._fails.append(now)
            return None
        token = secrets.token_urlsafe(24)
        dev = {"id": secrets.token_hex(5), "name": (name or "Telefon")[:40], "paired": now, "seen": now}
        self.devices[token_hash(token)] = dev
        self.new_pair_code()  # each code works once
        self.on_devices()
        return {"token": token, "device": dev}

    def device_for(self, token: str | None) -> dict | None:
        return self.devices.get(token_hash(token)) if token else None

    def remove(self, dev_id: str) -> None:
        for k, d in list(self.devices.items()):
            if d.get("id") == dev_id:
                del self.devices[k]
        self.on_devices()

    # ---------------------------------------------------------------- http
    def _handler(self):
        srv = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            server_version = "Hexora"
            timeout = 30

            def log_message(self, *a):
                pass

            def _send(self, code, body=b"", ctype="application/json", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def _json(self, code, obj):
                self._send(code, json.dumps(obj, ensure_ascii=False).encode())

            def _dev(self):
                d = srv.device_for(self.headers.get("X-Token"))
                if d:
                    d["seen"] = time.time()
                return d

            def _upload(self, dev, name: str):
                """Stream a file from the phone straight to Downloads\\Hexora (up to 2 GB)."""
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > 2 * 1024 ** 3:
                    return self._json(413, {"error": "size"})
                safe = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", os.path.basename(name or "dosya"))[:120].strip(" .") or "dosya"
                os.makedirs(srv.upload_dir, exist_ok=True)
                stem, ext = os.path.splitext(safe)
                path = os.path.join(srv.upload_dir, safe)
                k = 2
                while os.path.exists(path):
                    path = os.path.join(srv.upload_dir, f"{stem} ({k}){ext}")
                    k += 1
                left = n
                try:
                    with open(path + ".part", "wb") as f:
                        while left > 0:
                            chunk = self.rfile.read(min(1 << 20, left))
                            if not chunk:
                                raise OSError("connection closed")
                            f.write(chunk)
                            left -= len(chunk)
                    os.replace(path + ".part", path)
                except OSError:
                    try:
                        os.remove(path + ".part")
                    except OSError:
                        pass
                    return self._json(500, {"error": "write"})
                srv.on_file(path, dev)
                return self._json(200, {"ok": True, "name": os.path.basename(path)})

            def _raw(self, limit: int) -> bytes:
                n = int(self.headers.get("Content-Length") or 0)
                if n > limit:
                    # Read (and drop) a body that is only somewhat too long, so the phone gets a clean
                    # "too long" answer; on Windows an unread body makes the connection break instead.
                    if n <= limit * 4:
                        while n > 0:
                            n -= len(self.rfile.read(min(n, 65536)) or b"\0" * n)
                    self.close_connection = True
                    raise ValueError("too big")
                return self.rfile.read(n) if n else b""

            def _body(self) -> dict:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 8192:
                    raise ValueError("too big")
                return json.loads((self.rfile.read(n) if n else b"{}").decode() or "{}")

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path in STATIC:
                    name, ctype = STATIC[u.path]
                    try:
                        with open(os.path.join(WEB_DIR, name), "rb") as f:
                            return self._send(200, f.read(), ctype)
                    except OSError:
                        return self._send(404, b"missing", "text/plain")
                if u.path in srv.icons:
                    return self._send(200, srv.icons[u.path], "image/png", {"Cache-Control": "max-age=86400"})
                if u.path == "/icon.svg":
                    return self._send(200, ICON_SVG.encode(), "image/svg+xml", {"Cache-Control": "max-age=86400"})
                dev = self._dev()
                if not dev:
                    return self._json(401, {"error": "unpaired"})
                if u.path == "/api/state":
                    q = urllib.parse.parse_qs(u.query)
                    try:
                        since = int(q.get("since", ["-1"])[0])
                    except ValueError:
                        since = -1
                    st = srv.wait_state(since, 20) if since >= 0 else dict(srv.state)
                    st = dict(st, device=dev["name"])
                    st["events"] = [e for e in st["events"] if e["id"] > since] if since >= 0 else []
                    return self._json(200, st)
                if u.path.startswith("/api/img/"):
                    item = srv.images.get(u.path.rsplit("/", 1)[-1])
                    if not item:
                        return self._json(404, {"error": "gone"})
                    return self._send(200, item[1], "image/jpeg", {"Cache-Control": "private, max-age=600"})
                if u.path.startswith("/api/say/"):
                    item = srv._audio.get(u.path.rsplit("/", 1)[-1])
                    if not item:
                        return self._json(404, {"error": "gone"})
                    data = srv.make_audio(item[1].decode())
                    if not data:
                        return self._send(204, b"", "text/plain")
                    return self._send(200, data, "audio/mpeg", {"Cache-Control": "private, max-age=300"})
                return self._json(404, {"error": "not found"})

            do_HEAD = do_GET

            def do_POST(self):
                u = urllib.parse.urlparse(self.path)
                path = u.path
                if path == "/api/upload":
                    dev = self._dev()
                    if not dev:
                        return self._json(401, {"error": "unpaired"})
                    return self._upload(dev, urllib.parse.parse_qs(u.query).get("name", ["dosya"])[0])
                if path == "/api/hear":
                    if not self._dev():
                        return self._json(401, {"error": "unpaired"})
                    try:
                        pcm = self._raw(MAX_AUDIO)
                    except ValueError:
                        return self._json(413, {"error": "too long"})
                    return self._json(200, {"text": srv.on_hear(pcm) or ""})
                try:
                    body = self._body()
                except (ValueError, UnicodeDecodeError):
                    return self._json(400, {"error": "bad request"})
                if path == "/api/pair":
                    r = srv.pair(str(body.get("code", "")), str(body.get("name", "")))
                    if r is None:
                        return self._json(403, {"error": "bad code"})
                    if "error" in r:
                        return self._json(429, r)
                    return self._json(200, r)
                dev = self._dev()
                if not dev:
                    return self._json(401, {"error": "unpaired"})
                if path == "/api/ask":
                    text = str(body.get("text", ""))[:400].strip()
                    if not text:
                        return self._json(400, {"error": "empty"})
                    r = srv.on_ask(text, dev, bool(body.get("pc_voice", False))) or {}
                    if r.get("text") and body.get("voice", True):
                        r["audio"] = srv.audio_url(r["text"])
                    return self._json(200, r)
                if path == "/api/link":
                    url = str(body.get("url", "")).strip()
                    if not url.lower().startswith(("http://", "https://")):
                        return self._json(400, {"error": "not a link"})
                    return self._json(200, {"ok": bool(srv.on_link(url[:2000], dev))})
                if path == "/api/forget":
                    srv.remove(dev["id"])
                    return self._json(200, {"ok": True})
                return self._json(404, {"error": "not found"})

        return H


ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#6366f1"/></linearGradient></defs>
<rect width="64" height="64" rx="15" fill="url(#g)"/>
<g fill="#fff"><rect x="15" y="26" width="5" height="12" rx="2.5"/><rect x="23.5" y="19" width="5" height="26" rx="2.5"/>
<rect x="32" y="14" width="5" height="36" rx="2.5"/><rect x="40.5" y="21" width="5" height="22" rx="2.5"/>
<rect x="49" y="27" width="5" height="10" rx="2.5"/></g></svg>"""


# ------------------------------------------------------------------ certificate
def ensure_cert(folder: str, ips: list[str]) -> tuple[str, str] | None:
    """A self-signed certificate for this PC's addresses (made once, kept in the settings folder)."""
    cert, key = os.path.join(folder, "phone-cert.pem"), os.path.join(folder, "phone-key.pem")
    meta = os.path.join(folder, "phone-cert.json")
    try:
        with open(meta, encoding="utf-8") as f:
            have = set(json.load(f).get("ips", []))
        if os.path.exists(cert) and os.path.exists(key) and set(ips) <= have:
            return cert, key
    except (OSError, ValueError):
        pass
    try:
        import datetime
        import ipaddress

        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
    except ImportError:
        return None
    pk = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Hexora")])
    alt = [x509.IPAddress(ipaddress.ip_address(i)) for i in ips if i] + [x509.DNSName("localhost")]
    now = datetime.datetime.now(datetime.timezone.utc)
    crt = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(pk.public_key())
           .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
           .not_valid_after(now + datetime.timedelta(days=3650))
           .add_extension(x509.SubjectAlternativeName(alt), critical=False)
           .sign(pk, hashes.SHA256()))
    os.makedirs(folder, exist_ok=True)
    with open(key, "wb") as f:
        f.write(pk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                 serialization.NoEncryption()))
    with open(cert, "wb") as f:
        f.write(crt.public_bytes(serialization.Encoding.PEM))
    with open(meta, "w", encoding="utf-8") as f:
        json.dump({"ips": sorted(set(ips))}, f)
    return cert, key


def local_ips() -> list[str]:
    """This PC's addresses on the local network, most likely first."""
    import socket
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no packet is sent; this just picks the outgoing interface
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass
    def rank(ip: str) -> int:
        # virtual adapters (VirtualBox host-only, Hyper-V/WSL) rarely reach a phone: try them last
        if ip.startswith("192.168.56.") or ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31:
            return 1
        return 0
    ips.sort(key=rank)
    return ips or ["127.0.0.1"]
