"""A stand-in for SLATE, for the tests: it answers for the names you give it, signed the way SLATE signs.

The command has no setting that would send it to a stand-in. The tests run a copy of it, with the few lines changed that
copy_of_the_command names.
"""
import base64
import contextlib
import hashlib
import http.server
import importlib.machinery
import importlib.util
import json
import pathlib
import sys
import threading

FROMPT = pathlib.Path(__file__).resolve().parent.parent / "frompt"
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("frompt", str(FROMPT))
frompt = importlib.util.module_from_spec(importlib.util.spec_from_loader("frompt", loader))
loader.exec_module(frompt)


def copy_of_the_command(path, slate_address, home=None):
    """The command, but it asks for names at slate_address, a name may lead to plain http, and the policy is read wherever
    HOME says. If home is given, the two folders are that one and its 'state', whatever HOME says."""
    text = FROMPT.read_text("utf-8")
    changes = {'return f"https://{name}/.well-known/slate"': f"return f{slate_address!r}",
               'FAR = r"https://': 'FAR = r"https?://',
               "own = pwd.getpwuid(os.getuid()).pw_dir": "own = pathlib.Path.home()"}
    if home:
        changes['return pathlib.Path.home() / ".config" / "frompt"'] = f"return pathlib.Path({str(home)!r})"
        changes['return pathlib.Path.home() / ".local" / "state" / "frompt"'] = f"return pathlib.Path({str(home)!r}) / 'state'"
    for old, new in changes.items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")
    path.chmod(0o755)
    return path


@contextlib.contextmanager
def answering(handler, port=0):
    """A server on this machine, for as long as the block lasts."""
    with frompt.Server(("127.0.0.1", port), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()


def plain_host(folder, port=0):
    """Any web host: it hands out the files of a folder, and checks nothing."""
    class Files(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *rest):
            super().__init__(*rest, directory=str(folder))

        def log_message(self, *_):
            pass

    return answering(Files, port)


def encode(p):
    z = pow(p[2], frompt.P - 2, frompt.P)
    return (p[1] * z % frompt.P | (p[0] * z % frompt.P & 1) << 255).to_bytes(32, "little")


def ed_sign(seed, message):
    """(public key, signature). Only for these tests; the command itself never signs this way."""
    def number(*parts):
        return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little")
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little") & (1 << 254) - 8 | 1 << 254
    public, r = encode(frompt.times(a, frompt.BASE)), number(h[32:], message) % frompt.ORDER
    first = encode(frompt.times(r, frompt.BASE))
    return public, first + ((r + number(first, public, message) * a) % frompt.ORDER).to_bytes(32, "little")


class StandIn:
    """with StandIn() as names: names.address is where the copy of the command has to ask."""

    def __init__(self):
        self.slates = slates = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                raw = slates.get(self.path.split("/")[1], b"")
                self.send_response(503 if raw is None else 200 if raw else 404)
                self.send_header("Content-Length", str(len(raw or b"")))
                self.end_headers()
                self.wfile.write(raw or b"")

            def log_message(self, *_):
                pass

        self.server = answering(Handler)

    def __enter__(self):
        self.address = f"http://127.0.0.1:{self.server.__enter__()}/{{name}}/.well-known/slate"
        return self

    def __exit__(self, *what):
        self.server.__exit__(*what)

    def vouch(self, records, name="alice.example.org", seed=b"a" * 32, date=1000, lie=None):
        """What this name says: {record: value}. With 'lie', every value is swapped after it was signed."""
        signed = []
        for key, value in records.items():
            public, sig = ed_sign(seed, f"d={name}\nk={key}\nv={value}\nt=\nts={date}".encode())
            signed.append({"k": key, "v": lie or value, "t": [], "ts": date, "sig": base64.b64encode(sig).decode()})
        public = encode(frompt.times(int.from_bytes(hashlib.sha512(seed).digest()[:32], "little") & (1 << 254) - 8 | 1 << 254, frompt.BASE))
        self.slates[name] = json.dumps({"v": 2, "domain": name, "pubkey": base64.b64encode(public).decode(), "records": signed}).encode()

    def silence(self, name="alice.example.org"):
        self.slates[name] = None
