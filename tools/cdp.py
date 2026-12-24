"""Mini controlador de Edge sin interfaz (protocolo de depuración de Chrome, solo librería estándar) para probar el editor.

    from cdp import Navegador
    with Navegador("http://127.0.0.1:8765/#ZKICKSTART@221") as b:
        b.esperar("document.body.dataset.audio")
        b.js("reducir(2)")
        b.captura("x.png")
"""
import base64, json, os, socket, subprocess, time, urllib.request, tempfile, shutil

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class WS:
    def __init__(self, url):
        assert url.startswith("ws://")
        hostport, path = url[5:].split("/", 1)
        host, port = hostport.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=120)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += self.s.recv(4096)
        head, self.buf = resp.split(b"\r\n\r\n", 1)
        assert b" 101 " in head.split(b"\r\n")[0], head

    def send(self, text):
        data = text.encode()
        hdr = bytearray([0x81]); n = len(data)
        if n < 126: hdr.append(0x80 | n)
        elif n < 65536: hdr.append(0x80 | 126); hdr += n.to_bytes(2, "big")
        else: hdr.append(0x80 | 127); hdr += n.to_bytes(8, "big")
        mask = os.urandom(4); hdr += mask
        self.s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _need(self, n):
        while len(self.buf) < n:
            c = self.s.recv(1 << 20)
            if not c: raise ConnectionError("cerrado")
            self.buf += c

    def recv(self):
        out = b""
        while True:
            self._need(2)
            b0, b1 = self.buf[0], self.buf[1]; n = b1 & 0x7F; off = 2
            if n == 126: self._need(4); n = int.from_bytes(self.buf[2:4], "big"); off = 4
            elif n == 127: self._need(10); n = int.from_bytes(self.buf[2:10], "big"); off = 10
            self._need(off + n)
            out += self.buf[off:off + n]; self.buf = self.buf[off + n:]
            if b0 & 0x80:
                return out.decode("utf-8", "replace")


class Navegador:
    def __init__(self, url, ancho=1600, alto=900, puerto=9333):
        self.dir = tempfile.mkdtemp(prefix="edgecdp_")
        self.p = subprocess.Popen([EDGE, "--headless=new", "--mute-audio", "--disable-gpu", f"--remote-debugging-port={puerto}",
                                   "--autoplay-policy=no-user-gesture-required", f"--user-data-dir={self.dir}",
                                   f"--window-size={ancho},{alto}", url],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{puerto}/json"))
                pg = [t for t in tabs if t.get("type") == "page"]
                if pg: break
            except OSError:
                pass
            time.sleep(0.2)
        self.ws = WS(pg[0]["webSocketDebuggerUrl"]); self.n = 0
        self.consola = []
        self.cmd("Runtime.enable")

    def cmd(self, method, **params):
        self.n += 1; mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("method") == "Runtime.consoleAPICalled":
                self.consola.append(" ".join(str(a.get("value", a.get("description", ""))) for a in m["params"]["args"]))
            elif m.get("method") == "Runtime.exceptionThrown":
                self.consola.append("EXCEPCIÓN: " + json.dumps(m["params"]["exceptionDetails"])[:500])
            if m.get("id") == mid:
                if "error" in m: raise RuntimeError(m["error"])
                return m["result"]

    def js(self, expr):
        r = self.cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))
        return r["result"].get("value")

    def esperar(self, expr, timeout=60):
        t0 = time.time()
        while time.time() - t0 < timeout:
            v = self.js(expr)
            if v: return v
            time.sleep(0.25)
        raise TimeoutError(expr)

    def captura(self, path):
        d = self.cmd("Page.captureScreenshot", format="png")["data"]
        open(path, "wb").write(base64.b64decode(d))

    def raton(self, tipo, x, y, boton="left", mods=0):
        self.cmd("Input.dispatchMouseEvent", type=tipo, x=x, y=y, button=boton, clickCount=1, modifiers=mods)

    def tecla(self, key, code=None, mods=0, texto=None):
        for t in ("keyDown", "keyUp"):
            p = dict(type=t, key=key, code=code or key, modifiers=mods)
            if texto and t == "keyDown": p["text"] = texto
            self.cmd("Input.dispatchKeyEvent", **p)

    def __enter__(self): return self

    def __exit__(self, *a):
        try: self.p.kill(); self.p.wait(5)
        except Exception: pass
        shutil.rmtree(self.dir, ignore_errors=True)
