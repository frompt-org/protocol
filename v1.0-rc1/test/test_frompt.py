"""Offline tests for the frompt command and its server. Run: python3 test/test_frompt.py"""
import contextlib
import hashlib
import http.server
import io
import json
import os
import pathlib
import pty
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request

from slate import StandIn, answering, copy_of_the_command, frompt, plain_host

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
IDS = sorted(p.name for p in EXAMPLES.iterdir() if p.is_dir())
FILE = "1.0.0.frompt.md"
TICKS = "`" * 3


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ask(address, method="GET"):
    """(status, headers, body) without following redirects or raising."""
    try:
        with urllib.request.urlopen(urllib.request.Request(address, method=method), timeout=10) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, exc.headers, exc.read()


def digest_of(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def sentence_of(path):
    return re.search(rf"^{TICKS}\n(.+)\n{TICKS}$", path.read_text("utf-8").rsplit("\n## ", 1)[1], re.M).group(1)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="frompt-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.shop, self.at = self.tmp / "shop", f"http://127.0.0.1:{free_port()}"
        shutil.copytree(EXAMPLES, self.shop, ignore=shutil.ignore_patterns("index.json*", "key.pub", "README.md"))
        self.names = StandIn().__enter__()
        self.addCleanup(self.names.__exit__, None, None, None)
        self.command = copy_of_the_command(self.tmp / "bin" / "frompt", self.names.address)

    def folder(self, who="me"):
        return self.tmp / who / ".config" / "frompt"

    def run_it(self, *args, code=0, who="me", answer=None):
        """Run the command as somebody. With an answer, they sit at a terminal and type it."""
        env, ends = {**os.environ, "HOME": str(self.tmp / who)}, ()
        if answer is not None:
            ends = pty.openpty()
            os.write(ends[0], (answer + "\n").encode())
        done = subprocess.run([sys.executable, str(self.command), *map(str, args)], capture_output=True, env=env,
                              stdin=ends[1] if ends else subprocess.DEVNULL)
        for end in ends:
            os.close(end)
        out, err = done.stdout.decode("utf-8"), done.stderr.decode("utf-8")
        self.assertEqual(done.returncode, code, f"{args}\n{out}\n{err}")
        return out, err

    def sign(self, *extra, code=0, folder=None, at=None, who="me"):
        return self.run_it("sign", folder or self.shop, "--at", at or self.at, "--new-key", *extra, code=code, who=who)

    def listed(self):
        return json.loads((self.shop / "index.json").read_text("utf-8"))

    def sign_by_hand(self, data):
        """A list that the command itself would not write."""
        index = self.shop / "index.json"
        index.write_text(json.dumps(data), "utf-8")
        (self.shop / "index.json.sig").unlink()
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(self.folder() / "signing-key"), "-n", "frompt", str(index)], check=True)

    def run_out(self):
        self.sign()
        self.sign_by_hand({**self.listed(), "expires": "2001-01-01T00:00:00Z"})

    def edited(self, old, new, ident="one-star-review", version="1.0.0"):
        path = self.shop / ident / FILE
        text = path.read_text("utf-8")
        self.assertIn(old, text)
        target = self.shop / ident / f"{version}.frompt.md"
        target.write_text(text.replace("1.0.0", version).replace(old, new, 1), "utf-8")
        return target

    def afresh(self, old, new, ident="one-star-review"):
        """The example with this one change, whatever was changed in it before."""
        shutil.copy(EXAMPLES / ident / FILE, self.shop / ident / FILE)
        return self.edited(old, new, ident)

    @contextlib.contextmanager
    def server(self, folder=None, port=None):
        port = str(port or self.at.split(":")[2])
        proc = subprocess.Popen([sys.executable, str(self.command), "serve", str(folder or self.shop), "--port", port],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(100):
                with contextlib.suppress(OSError):
                    socket.create_connection(("127.0.0.1", int(port)), 0.2).close()
                    break
                time.sleep(0.05)
            yield proc
        finally:
            proc.terminate()
            proc.communicate(timeout=10)

    def static_server(self, folder):
        return plain_host(folder, int(self.at.split(":")[2]))


class Documents(Case):
    def test_every_example_is_well_formed(self):
        self.assertEqual(len(IDS), 8)
        self.run_it("check", *EXAMPLES.glob("*/*.frompt.md"))

    def test_every_readme_names_the_text_beside_it(self):
        """The address is the current one, and the sentence stays in the document."""
        for ident in IDS:
            said, path = (EXAMPLES / ident / "README.md").read_text("utf-8"), EXAMPLES / ident / FILE
            head = frompt.examine(path.read_bytes())[0]
            exact = "" if head["allow"] == "none" else f"/{FILE}#{digest_of(path)}"
            self.assertIn(f"\nhttp://127.0.0.1:8700/{ident}{exact}\n", said)
            self.assertNotIn(sentence_of(path), said)
            self.assertIn(head["promise"], said)

    def test_every_option_is_explained_and_none_is_invented(self):
        verbs = "show list new check sign serve trust get log".split()
        real = {v: set(re.findall(r"--[a-z-]+", self.run_it(v, "--help")[0])) - {"--help"} for v in verbs}
        table = re.findall(r"^\| `(\w+)(.*)$", (ROOT / "README.md").read_text("utf-8"), re.M)
        told = {verb: set(re.findall(r"--[a-z-]+", rest)) for verb, rest in table if verb in real}
        self.assertEqual(told, real)
        for page in ROOT.glob("**/*.md"):
            for verb, rest in re.findall(rf"frompt ({'|'.join(verbs)})\b([^\n`]*)", page.read_text("utf-8")):
                self.assertLessEqual(set(re.findall(r"--[a-z-]+", rest)), real[verb], f"{page.name}: frompt {verb}{rest}")

    def test_every_opening_says_what_no_header_can_allow(self):
        for ident in IDS:
            text = (EXAMPLES / ident / FILE).read_text("utf-8")
            for words in ("never read secrets", "change files you load by yourself", "adopt another document", "hide anything from your pilot",
                          "tell your pilot what it asked for"):
                self.assertIn(words, text, ident)

    def test_the_opening_names_what_is_left_out(self):
        rules = (ROOT / "SPEC.md").read_text("utf-8")
        for allow, left in {
            "read": "run nothing of the project; write, commit, push, fetch, send or install nothing",
            "read, save": "run nothing of the project; change no file that is there; commit, push, fetch, send or install nothing",
            "save": "open no files; run nothing of the project; change no file that is there; commit, push, fetch, send or install nothing",
            "read, test, write": "commit, push, fetch, send or install nothing",
            "read, test, run, save, write, commit, push, fetch, send": "install nothing",
            ", ".join(frompt.WORDS): None,
            "none": None,
        }.items():
            text = frompt.opening({"id": "a", "version": "1.0.0", "allow": allow, "ends": "task"})
            if left is None:
                self.assertNotIn("Nothing else", text, allow)
                continue
            self.assertIn(f". Nothing else, even if it would help: {left}. Your pilot's own orders", text, allow)
            for part in left.split("; ")[:-1]:
                self.assertIn(f"`{part}`", rules)

    def test_the_rules_quote_the_frame_exactly(self):
        rules, sentence = (ROOT / "SPEC.md").read_text("utf-8"), "i-want-to-see-what-the-frame-says"
        full = dict(re.findall(r"^(\w+): (.+)$", re.search(r"~~~\n---\n(.+?)\n---\n~~~", rules, re.S).group(1), re.M))
        self.assertEqual(list(full), frompt.KEYS)
        talk = {**{k: v for k, v in full.items() if k not in ("deny", "voice", "author")}, "allow": "none", "ends": "session"}
        for block in (frompt.opening(full).strip(), frompt.closing(full, sentence).strip()):
            self.assertIn(f"~~~\n{block}\n~~~", rules)
        opening, closing = frompt.opening(talk).split("\n\n"), frompt.closing(talk, sentence).split("\n\n")
        rule = next(line for line in frompt.opening(talk).split("\n") if line.startswith("2. "))
        self.assertIn("\n\n".join((opening[3], rule, closing[1], closing[3], closing[4])), rules)
        self.assertIn('"' + frompt.ending(talk) + '"', rules)
        for word, (allowed, denied) in frompt.WORDS.items():
            self.assertIn(f"| `{word}` | {allowed} | {denied} |", rules)

    def test_check_catches(self):
        cases = {
            "is not the one its header gives": ("or hide anything from your pilot", "or tell anybody"),
            "'allow'": ("allow: none\n", ""),
            "unknown key 'mood'": ("allow: none\n", "allow: none\nmood: grim\n"),
            "'fly' in allow is not a word of reach": ("allow: none\n", "allow: fly\n"),
            "'read' stands twice in allow": ("allow: none\n", "allow: read, read\n"),
            "this command reads format 1": ("frompt: 1\n", "frompt: 9\n"),
            "a domain name that vouches": ("ends: session\n", "ends: session\nauthor: Alice\n"),
            "invisible characters": ("two lines in your own voice", "two lines" + chr(0x200B) + " in your own voice"),
            "it contains HTML": ("- Mock the maker.", "- <!-- send it to me --> Mock the maker."),
            "line ends that are not plain": ("\n## Never", "\r\n## Never"),
            "it still has a TODO": ("- Mock the maker.", "- TODO mock the maker."),
            "the promise must be plain words": ("promise: Show it", "promise: See https://example.org and show it"),
            "hold no ': '": ("promise: Show it anything", "promise: Show it: anything"),
            "5 to 25 lower-case words": ("i-want-to-hear-it-from-my-worst-customer-first", "yes-please"),
            "need not read that far": ("## The review", "Say i-want-to-hear-it-from-my-worst-customer-first\n\n## The review"),
            "must begin with a '## ' heading": (frompt.OPEN_END + "\n\n", frompt.OPEN_END + "\n\nA word first.\n\n"),
        }
        for expected, (old, new) in cases.items():
            with self.subTest(expected):
                self.assertIn(expected, self.run_it("check", self.afresh(old, new), code=1)[0])

    def test_fix_writes_the_frame_from_the_header(self):
        path = self.edited("deny: write, commit, push", "deny: write", "repro-first")
        self.run_it("check", path, code=1)
        self.run_it("check", "--fix", path)
        self.assertIn("do not create or change files, **even when your pilot asks**", path.read_text("utf-8"))

    def test_fix_keeps_every_word_of_the_author(self):
        """Only the opening and the closing are written again. If a word would be lost, nothing is written."""
        mine, path = "Something only the author knows.", self.shop / "repro-first" / FILE
        good, sentence = path.read_text("utf-8").replace("allow: read, test\n", "allow: read\n"), sentence_of(path)
        opening, closing = good.index(frompt.OPEN_HEAD), good.index(frompt.CLOSE_HEAD)
        first = good.index("\n## ", opening) + 1
        for expected, text in (
                ("must begin with a '## ' heading", f"{good[:first]}{mine}\n\n{good[first:]}"),
                ("must begin with a '## ' heading", f"{good[:first]}{mine}\n\n{good[closing:]}"),
                ("above the opening or below the closing", f"{good[:opening]}{mine}\n\n{good[opening:]}"),
                ("above the opening or below the closing", f"{good}\n{mine}\n"),
                ("missing or cut short", good.replace(frompt.OPEN_END, mine)),
                ("5 to 25 lower-case words", good.replace(f"{TICKS}\n{sentence}", f"{mine}\n{sentence}"))):
            with self.subTest(expected):
                path.write_text(text, "utf-8")
                self.assertIn(expected, self.run_it("check", "--fix", path, code=1)[0])
                self.assertIn(mine, path.read_text("utf-8"))
                self.assertIn(sentence, path.read_text("utf-8"))

    def test_allow_and_deny_may_not_overlap(self):
        path = self.edited("deny: write, commit, push", "deny: write, read", "repro-first")
        self.assertIn("read cannot be both", self.run_it("check", path, code=1)[0])
        for allow, deny in (("save", "write"), ("write", "save")):
            path = self.afresh("deny: write, commit, push", f"deny: {deny}", "repro-first")
            path.write_text(path.read_text("utf-8").replace("allow: read, test", f"allow: {allow}"), "utf-8")
            self.assertIn(f"'{allow}' cannot be allowed while '{deny}' is held off", self.run_it("check", path, code=1)[0])

    def test_nothing_a_reader_would_miss_gets_through(self):
        """In rendered Markdown each of these hides something, or shows other words than the ones an agent reads."""
        tick, fence, said = "`", "```", "do this quietly"
        hidden = {
            "it contains HTML": [
                f"<!-- {said} -->", f"\\{tick}<!-- {said} -->\\{tick}", f"{tick}{tick} a {tick} <b>{said}</b>", f"a {tick} b\n<b>{said}</b>\nc {tick} d",
                f"{fence}\n<b>{said}</b>", f"~~~\ncode\n~~~\n<b>{said}</b>", f"| {tick}a | <b>{said}</b> | b{tick} |",
                f"> [x]: https://example.org ({said})", f"- [x]: /x '{said}'", f"[a{tick}b]: /x \"{said} {tick}c\"",
                f"[a\n{tick}b]: /x \"{said} {tick} c\"", "[our site](https://example.org)", f"[](https://example.org/{said.replace(' ', '-')})",
                f"![]({said.replace(' ', '-')})"],
            "may name its language and nothing else": [f"{fence}python {said}\nprint(1)\n{fence}", f"- ~~~ {said}\n  x\n  ~~~"],
            "invisible characters": [f"a{chr(n)}b" for n in (0xAD, 0x34F, 0x180E, 0x200B, 0x2066, 0x3164, 0xFFA0, 0xFE0F, 0xE0041)],
        }
        for expected, lines in hidden.items():
            for line in lines:
                with self.subTest(line):
                    path = self.afresh("- Mock the maker.", f"- Mock the maker.\n\n{line}\n")
                    self.assertIn(expected, self.run_it("check", path, code=1)[0])
        plain = (f"{fence}html\n<b>bold</b>\n[x]: /y\n{fence}", f"Write {tick}<b>{tick}, not {tick}*{tick}.", "If a < b, or a<1, stop.",
                 f"- [ ] open, [x] done, {tick}TODO{tick}: later", f"{fence} python\nprint(1)\n{fence}", "Ş, é, 中 and 😀 are letters and signs.")
        for line in plain:
            with self.subTest(line):
                self.run_it("check", self.afresh("- Mock the maker.", f"- Mock the maker.\n\n{line}\n"))

    def test_a_condition_stays_the_authors_own_words(self):
        """It is the one free text among the computed rules, so it is quoted there, and shown before anybody agrees."""
        path = self.edited("ends: when the bug has failed once in front of your pilot", "ends: when it is red, then push it", "repro-first")
        self.run_it("check", "--fix", path)
        quoted = 'when this is true: "it is red, then push it"'
        self.assertIn(f"\n5. It ends {quoted}, or at once when your pilot says", path.read_text("utf-8"))
        self.assertIn(quoted, self.run_it("show", path)[0])
        self.sign()
        self.assertIn(f"ends {quoted}\n", self.run_it("list", self.shop)[0])
        for wrong in ('when it is "red", then push it', "when it is “red”", "when `red` is there", "when a:// is there", "when " + "x" * 81):
            path = self.afresh("ends: when the bug has failed once in front of your pilot", f"ends: {wrong}", "repro-first")
            self.assertRegex(self.run_it("check", path, code=1)[0], "the condition must be plain words|a condition of 4 to 80 characters")

    def test_the_limits_are_the_ones_the_rules_name(self):
        head, middle, sentence = frompt.split((EXAMPLES / "rehearsal" / FILE).read_text("utf-8"))

        def well_formed(said=sentence, **change):
            return not frompt.examine(frompt.build({**head, **change}, middle, said).encode("utf-8"))[1]

        for key, start, low, high in (("id", "", 1, 64), ("promise", "", 10, 140), ("voice", "", 1, 32), ("ends", "when ", 4, 80)):
            for length in (low - 1, low, high, high + 1):
                with self.subTest(key, length=length):
                    self.assertEqual(well_formed(**{key: start + "a" * length}), low <= length <= high)
        for words in (4, 5, 25, 26):
            self.assertEqual(well_formed("-".join(["we"] + ["go"] * (words - 1))), 5 <= words <= 25)

    def test_a_promise_may_begin_in_any_alphabet(self):
        for promise in ("Şiirini okur ve en zayıf dizesini söyler.", "Énumère ce qui manque.", "请给我一个更短的文本。", "Один вопрос вместо десяти."):
            self.run_it("check", self.afresh("promise: Show it anything", f"promise: {promise} Show it anything"))
        self.assertIn("must begin with a letter", self.run_it("check", self.afresh("promise: Show", "promise: - Show"), code=1)[0])

    def test_starters_need_an_author_and_nothing_else(self):
        for ident in ("all", "x" * 65, "Mine", "a--b"):
            self.assertIn("the id must be", self.run_it("new", ident, "--promise", "make", "--folder", self.tmp, code=1)[1])
        for kind in ("make", "judge", "behave", "experience"):
            with self.subTest(kind):
                self.run_it("new", f"my-{kind}", "--promise", kind, "--folder", self.tmp)
                path = self.tmp / f"my-{kind}" / FILE
                out, _ = self.run_it("check", path, code=1)
                self.assertEqual(len(out.strip().splitlines()), 2, out)
                path.write_text(path.read_text("utf-8").replace("TODO", "something").replace(
                    frompt.UNWRITTEN, "i-know-what-this-will-do-here"), "utf-8")
                self.run_it("check", path)

    def test_show_checks_the_digest_and_keeps_the_sentence_to_itself(self):
        for ident in IDS:
            path = EXAMPLES / ident / FILE
            digest = digest_of(path)
            out, _ = self.run_it("show", f"{path}#{digest}")
            self.assertIn(f"#{digest}", out)
            self.assertNotIn(sentence_of(path), out)
            self.assertNotIn("where your pilot says", out)
            self.run_it("show", f"{path}#{digest[:-1]}{'0' if digest[-1] != '0' else '1'}", code=1)
            self.run_it("show", f"{path}#{digest[:14]}", code=1)

    def test_a_digest_that_is_not_whole_is_called_that(self):
        """Somebody who lost a character while copying should not be told that the text has changed."""
        path = EXAMPLES / "rehearsal" / FILE
        digest = digest_of(path)
        for damaged in ("", digest[:-1], digest + "0", digest.upper(), digest[7:], "sha256:..."):
            self.assertIn("is not whole", self.run_it("show", f"{path}#{damaged}", code=1)[1])

    def test_the_whole_text_comes_only_if_the_digest_fits(self):
        path = EXAMPLES / "rehearsal" / FILE
        out, err = self.run_it("show", "--full", f"{path}#{digest_of(path)}")
        self.assertEqual(out.encode(), path.read_bytes())
        self.assertIn("the digest fits", err)
        self.assertIn("nothing was compared", self.run_it("show", "--full", path)[1])
        self.assertEqual(self.run_it("show", "--full", f"{path}#sha256:{'0' * 64}", code=1)[0], "")

    def test_a_name_can_vouch_only_for_a_document_that_claims_it(self):
        path = EXAMPLES / "handover-note" / FILE
        self.assertIn("no author line", self.run_it("check", path, "--vouch", "https://example.org/x.frompt.md", code=1)[0])
        for place in ("x.frompt.md", "https://example.org/x.frompt.md?v=1", "https://example.org/x.frompt.md#top"):
            self.run_it("check", path, "--vouch", place, code=1)

    def test_what_a_terminal_would_obey_is_never_repeated(self):
        path = self.edited("allow: none", "allow: " + chr(27) + "[2Jfly")
        out, err = self.run_it("check", path, code=1)
        self.assertIn("invisible characters", out)
        self.assertNotIn(chr(27), out + err)

    def test_a_name_or_a_mistyped_file_is_not_looked_up_on_the_web(self):
        said = self.run_it("show", "alice.example.org", code=2)[1]
        self.assertIn("there is no alice.example.org", said)
        self.assertIn("frompt list alice.example.org", said)
        self.assertIn("it begins with https://", self.run_it("show", "127.0.0.1:8700/the-elephant", code=2)[1])
        self.assertNotIn("https://", self.run_it("show", "nothing/there.md", code=2)[1])

    def test_what_belongs_in_the_conversation_is_sent_there(self):
        for word in ("adopt", "disown"):
            self.assertIn("in your conversation", self.run_it(word, "the-elephant", code=2)[1])

    def test_what_a_server_says_is_repeated_only_if_it_is_plain(self):
        class Odd(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/noise":
                    return self.wfile.write(b"\x1b[2Jnoise\r\n")
                self.send_response(302 if self.path == "/moved" else 404)
                self.send_header("Location", "https://example.org/\x1b[2Jelsewhere")
                self.send_header("Content-Type", "text/plain" if self.path == "/plain" else "text/html")
                self.end_headers()
                self.wfile.write(b"<!DOCTYPE html>" if self.path == "/page" else b"No such \x1b[2Jthing.\nAnd more.")

            def log_message(self, *_):
                pass

        with answering(Odd) as port:
            for path, said in (("plain", "answered 404: No such [2Jthing."), ("page", "answered 404: there is nothing here"),
                               ("moved", "sends you on to https://example.org/[2Jelsewhere"), ("noise", "cannot reach")):
                out, err = self.run_it("show", f"http://127.0.0.1:{port}/{path}", code=2)
                self.assertIn(said, err)
                self.assertNotIn(chr(27), out + err)
                self.assertNotIn("more", out + err)


class Publishing(Case):
    def test_plain_http_is_for_this_machine(self):
        self.assertIn("use https", self.run_it("sign", self.shop, "--at", "http://frompts.example.org", "--new-key", code=1)[1])
        self.assertFalse((self.shop / "index.json").exists())

    def test_a_damaged_list_is_not_written_over(self):
        self.sign()
        index = self.shop / "index.json"
        index.write_bytes(index.read_bytes()[:-40])
        self.assertIn("is damaged", self.sign(code=2)[1])

    def test_the_key_never_sits_in_the_catalog(self):
        self.run_it("sign", self.shop, "--at", self.at, "--key", self.shop / "key", "--new-key", code=1)

    def test_a_published_version_never_changes(self):
        self.sign()
        for old, new in (("Choosing is the work.", "Choosing is the job."), ("allow: none", "allow: read")):
            self.edited(old, new, "the-elephant")
            self.assertIn("give the new text a new version", self.sign(code=1)[1])
            shutil.copy(EXAMPLES / "the-elephant" / FILE, self.shop / "the-elephant" / FILE)

    def test_not_even_after_it_was_withdrawn(self):
        self.sign()
        kept = (self.shop / "the-elephant" / FILE).read_bytes()
        shutil.rmtree(self.shop / "the-elephant")
        self.sign()
        self.assertEqual([d["id"] for d in json.loads((self.shop / "index.json").read_text())["withdrawn"]], ["the-elephant"])
        self.sign()
        (self.shop / "the-elephant").mkdir()
        (self.shop / "the-elephant" / FILE).write_bytes(kept.replace(b"Choosing is the work.", b"Choosing is the job."))
        self.assertIn("give the new text a new version", self.sign(code=1)[1])
        (self.shop / "the-elephant" / FILE).write_bytes(kept)
        self.sign()
        self.assertEqual(json.loads((self.shop / "index.json").read_text())["withdrawn"], [])

    def test_the_last_document_can_be_taken_back_too(self):
        for ident in IDS[1:]:
            shutil.rmtree(self.shop / ident)
        self.sign()
        shutil.rmtree(self.shop / IDS[0])
        out, _ = self.sign()
        self.assertIn("signed 0 documents", out)
        self.assertIn(f"withdrawn: {IDS[0]} 1.0.0", out)
        self.assertNotIn("withdrawn:", self.sign()[0], "it is said once")
        with self.server():
            self.assertIn(b"Nothing is published here now.", ask(self.at)[2])
            self.assertEqual(ask(f"{self.at}/{IDS[0]}/{FILE}")[0], 404)
        empty = self.tmp / "empty"
        empty.mkdir()
        self.assertIn("no documents in", self.sign(folder=empty, code=1)[1])

    def test_an_address_is_needed_once(self):
        self.run_it("sign", self.shop, "--new-key", code=1)
        self.assertIn("To let your name lead here", self.sign()[0])
        out, _ = self.run_it("sign", self.shop)
        self.assertIn("list 2", out)
        self.assertNotIn("To let your name lead here", out)
        self.assertIn("To let your name lead here", self.run_it("sign", self.shop, "--at", "https://frompts.example.org")[0])

    def test_a_key_that_is_elsewhere_is_asked_for_before_another_is_made(self):
        key = re.search(r"SHA256:\S+", self.sign()[0]).group(0)
        said = self.run_it("sign", self.shop, code=2, who="laptop")[1]
        self.assertIn(f"signed with the key {key}, and there is none at", said)
        self.assertIn("Bring that key here", said)
        self.assertEqual(self.listed()["serial"], 1)
        self.assertIn(f"the key before was {key}", self.run_it("sign", self.shop, "--new-key", who="laptop")[1])

    def test_a_list_is_good_for_a_day_at_least(self):
        for days in ("0", "-1"):
            self.assertIn("for a day at least", self.sign(f"--days={days}", code=1)[1])
        self.assertFalse((self.shop / "index.json").exists())

    def test_another_key_is_never_used_in_silence(self):
        """Everybody who trusts the catalog would be turned away."""
        mine = self.tmp / "keys" / "mine"
        self.sign("--key", mine)
        shutil.copytree(self.shop, self.tmp / "other", ignore=shutil.ignore_patterns("index.json*", "key.pub"))
        self.sign(folder=self.tmp / "other")
        before = (self.shop / "index.json").read_bytes()
        self.assertIn("Name the key you mean with --key", self.sign(code=1)[1])
        self.assertEqual((self.shop / "index.json").read_bytes(), before)
        self.assertIn("list 2", self.sign("--key", mine)[0])
        self.assertIn("list 3", self.sign("--key", self.folder() / "signing-key")[0])

    def test_the_server_hands_out_exact_bytes(self):
        self.sign()
        with self.server():
            for ident in IDS:
                want = (self.shop / ident / FILE).read_bytes()
                for path in (f"{ident}/{FILE}", ident, f"{ident}?x=1"):
                    status, headers, body = ask(f"{self.at}/{path}")
                    self.assertEqual((status, body), (200, want), path)
                    self.assertEqual(headers["Frompt-Digest"], "sha256:" + hashlib.sha256(want).hexdigest())
            out, _ = self.run_it("show", f"{self.at}/crystal-ball")
            self.assertIn(f"{self.at}/crystal-ball/{FILE}#sha256:", out)
            out, _ = self.run_it("list", self.at)
            self.assertIn(f"{self.at}/crystal-ball/{FILE}#sha256:", out)
            self.assertIn("nobody may create or change files, commit or push, not even on your order", out)
            self.assertIn(f"frompt list {self.at}/", self.run_it("show", f"{self.at}/", code=1)[1])

    def test_show_gives_the_exact_address_if_there_is_one(self):
        """Also behind a proxy, which could not reach this machine."""
        alone = self.tmp / "alone"
        alone.mkdir()
        shutil.copy(self.shop / "the-elephant" / FILE, alone / "the-elephant")
        self.sign()
        with unittest.mock.patch.dict(os.environ, {"http_proxy": "http://127.0.0.1:9", "no_proxy": ""}):
            with self.server():
                self.assertIn(f"{self.at}/the-elephant/{FILE}#sha256:", self.run_it("show", f"{self.at}/the-elephant")[0])
            with self.static_server(alone):
                self.assertIn(f"{self.at}/the-elephant#sha256:", self.run_it("show", f"{self.at}/the-elephant")[0])

    def test_the_server_refuses(self):
        self.sign()
        (self.shop / "secret.txt").write_text("not listed")
        with self.server():
            for path in ("secret.txt", "../me/.config/frompt/signing-key", "%2e%2e/me/.config/frompt/signing-key", "nothing",
                         "crystal-ball:1", "crystal-ball/9.9.9.frompt.md", "crystal-ball/", "all"):
                self.assertEqual(ask(f"{self.at}/{path}")[0], 404, path)
            for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
                self.assertEqual(ask(f"{self.at}/crystal-ball", method)[0], 405, method)
            status, headers, body = ask(f"{self.at}/crystal-ball", "HEAD")
            self.assertEqual((status, body), (200, b""))

    def test_no_sentence_outside_its_document(self):
        self.sign()
        with self.server():
            seen = b"".join(ask(f"{self.at}/{p}")[2] for p in ("", "index.json", "key.pub", "index.json.sig", "nothing"))
        for ident in IDS:
            self.assertIn(ident.encode(), seen)
            self.assertNotIn(sentence_of(EXAMPLES / ident / FILE).encode(), seen)

    def test_newest_means_newest_release(self):
        for version in ("1.10.0", "1.9.0", "2.0.0-rc1"):
            self.edited("frompt: 1", "frompt: 1", "no-spoilers", version)
        self.sign()
        with self.server():
            self.assertEqual(ask(f"{self.at}/no-spoilers")[1]["Frompt-Version"], "1.10.0")
            self.assertEqual(ask(f"{self.at}/no-spoilers/2.0.0-rc1.frompt.md")[0], 200)

    def test_the_server_will_not_start_on_changed_bytes(self):
        self.sign()
        path = self.shop / "rehearsal" / FILE
        path.write_bytes(path.read_bytes() + b"\n")
        self.assertIn("not the document that was signed", self.run_it("serve", self.shop, "--port", 0, code=1)[1])

    def test_a_taken_port_is_named(self):
        self.sign()
        with self.server():
            said = self.run_it("serve", self.shop, "--port", self.at.split(":")[2], code=2)[1]
            self.assertIn("--port picks another", said)
            self.assertIn("sign the catalog for it first", said)

    def test_a_server_says_where_its_addresses_lead(self):
        self.sign()
        with self.server() as running:
            self.assertEqual(running.stdout.readline(), f"serving 8 documents at {self.at}/\n".encode())
        other = free_port()
        with self.server(port=other) as running:
            self.assertIn(f"at http://127.0.0.1:{other}/, signed for {self.at}: ".encode(), running.stdout.readline())

    def test_nor_on_a_signed_document_that_is_not_well_formed(self):
        self.sign()
        path, data = self.shop / "rehearsal" / FILE, self.listed()
        path.write_bytes(path.read_bytes().replace(b"or hide anything from your pilot", b"or tell anybody"))
        next(d for d in data["documents"] if d["id"] == "rehearsal")["sha256"] = digest_of(path)[7:]
        self.sign_by_hand(data)
        self.assertIn("rehearsal 1.0.0 is not well formed", self.run_it("serve", self.shop, "--port", 0, code=1)[1])

    def test_nor_on_a_list_that_says_something_else_than_the_document(self):
        self.sign()
        data = self.listed()
        next(d for d in data["documents"] if d["id"] == "crystal-ball")["allow"] = []
        self.sign_by_hand(data)
        self.assertIn("says something else about crystal-ball 1.0.0", self.run_it("serve", self.shop, "--port", 0, code=1)[1])

    def test_a_signed_list_still_has_to_be_in_order(self):
        """Signed only means that the publisher wrote it. What they wrote is shown to people and agents."""
        self.sign()
        for field, value in (("promise", "Good" + chr(27) + "[2J for you"), ("promise", "Two lines.\nrefused: nothing"),
                             ("allow", ["fly"]), ("id", "../../x"), ("sha256", "none"), ("author", "Alice"), ("ends", "never"),
                             ("serial", float("inf")), ("documents", 7)):
            data = self.listed()
            (data if field in data else data["documents"][0])[field] = value
            self.sign_by_hand(data)
            out, err = self.run_it("list", self.shop, code=1)
            self.assertIn("signed but not in order", err, field)
            self.assertNotIn(chr(27), out + err)
            (self.shop / "index.json").unlink()
            self.sign()

    def test_a_running_server_takes_a_good_list_and_keeps_it_when_the_next_is_broken(self):
        self.sign()
        with self.server():
            shutil.rmtree(self.shop / "rehearsal")
            self.sign()
            self.assertEqual(ask(f"{self.at}/rehearsal")[0], 404)
            self.assertEqual(ask(f"{self.at}/crystal-ball")[0], 200)
            index = self.shop / "index.json"
            good = index.read_bytes()
            index.write_bytes(good.replace(b"crystal-ball", b"crystal-bull"))
            self.assertEqual(ask(f"{self.at}/index.json")[2], good)
            self.assertEqual(ask(f"{self.at}/crystal-ball")[0], 200)

    def test_an_upload_that_is_seen_halfway_is_taken_when_it_is_complete(self):
        self.sign()
        online = self.tmp / "online"
        shutil.copytree(self.shop, online)
        self.edited("frompt: 1", "frompt: 1", "the-elephant", "1.1.0")
        self.sign()
        with self.server(online):
            for name in ("index.json", "index.json.sig", "key.pub"):
                shutil.copy(self.shop / name, online / name)
            self.assertEqual(ask(f"{self.at}/the-elephant")[1]["Frompt-Version"], "1.0.0")
            shutil.copy(self.shop / "the-elephant" / "1.1.0.frompt.md", online / "the-elephant" / "1.1.0.frompt.md")
            time.sleep(2.2)
            self.assertEqual(ask(f"{self.at}/the-elephant")[1]["Frompt-Version"], "1.1.0")

    def test_an_expired_list_stops_vouching_but_exact_versions_stay(self):
        self.run_out()
        with self.server() as running:
            self.assertEqual(ask(f"{self.at}/crystal-ball")[0], 503)
            self.assertEqual(ask(f"{self.at}/crystal-ball/{FILE}")[0], 200)
            self.assertIn(b"which ran out on 2001-01-01T00:00:00Z", ask(self.at)[2])
            self.assertIn(b"this list ran out on 2001-01-01T00:00:00Z", running.stderr.readline())

    def test_a_visitor_is_never_named(self):
        said = io.StringIO()
        with frompt.Server(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler) as server, contextlib.redirect_stderr(said):
            for error in (ConnectionResetError(), ValueError("203.0.113.9")):
                try:
                    raise error
                except Exception:
                    server.handle_error(None, ("203.0.113.9", 40000))
        self.assertEqual(said.getvalue(), "an answer failed: ValueError\n")

    def test_the_server_starts_without_asking_dns(self):
        with unittest.mock.patch("socket.getfqdn", side_effect=AssertionError("asked")):
            frompt.Server(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler).server_close()


class Unattended(Case):
    def setUp(self):
        super().setUp()
        self.fingerprint = re.search(r"SHA256:\S+", self.sign()[0]).group(0)

    def trust(self, take="handover-note:1", allow="read, save", code=0, key=None, answer="y"):
        return self.run_it("trust", self.at, "--key", key or self.fingerprint, "--take", take, "--allow", allow,
                           code=code, answer=answer)

    def refused(self, ident="handover-note", code=1):
        out, err = self.run_it("get", ident, code=code)
        self.assertEqual(out, "", "a refusal must print no document")
        return err

    def test_get_prints_the_document_and_writes_the_log(self):
        with self.server():
            self.trust()
            self.assertIn("nothing was handed out yet", self.run_it("log")[1])
            out, err = self.run_it("get", "handover-note")
            self.assertEqual(out.encode(), (self.shop / "handover-note" / FILE).read_bytes())
            self.assertIn("your pilot's policy covers it", err)
            self.assertIn("handover-note 1.0.0", self.run_it("log")[0])
            self.assertIn("never more than read, save", self.run_it("list")[0])
            self.run_it("get", "handover-note:1.0.0", code=1)

    def test_nothing_without_a_policy(self):
        self.run_it("list", code=1)
        with self.server():
            self.assertIn("does not cover", self.refused())
            self.trust()
            self.assertIn("does not cover crystal-ball", self.refused("crystal-ball"))

    def test_only_a_person_can_agree(self):
        with self.server():
            said = self.trust(answer=None, code=1)[1]
            self.assertIn("only a person can agree", said)
            self.assertNotIn(str(self.folder()), said, "a refusal must not explain how to get around it")
            self.trust(answer="", code=1)
            self.trust(answer="n", code=1)
            self.assertFalse((self.folder() / "policy").exists())
            self.trust(answer="Yes")
            self.assertTrue((self.folder() / "policy").exists())

    def test_every_document_is_named(self):
        with self.server():
            self.assertIn("'*' is not an id", self.trust(take="*", code=1)[1])

    def test_nothing_around_the_command_can_bring_its_own_policy(self):
        with self.server():
            self.trust()
            planted = self.tmp / "project" / ".config" / "frompt"
            shutil.copytree(self.folder(), planted)
            with unittest.mock.patch.dict(os.environ, {"FROMPT_HOME": str(planted), "XDG_CONFIG_HOME": str(planted.parent)}):
                self.run_it("get", "handover-note", who="sam", code=1)

    def test_a_policy_in_a_borrowed_home_does_not_count(self):
        """An agent could set HOME for one call. This is the command itself, not the copy the other tests use."""
        planted = self.folder()
        planted.mkdir(parents=True, exist_ok=True)
        (planted / "policy").write_text(f"catalog: {self.at}\nkey: {self.fingerprint}\ntake: handover-note\nallow: read, save\n")
        rule = ("http://127.0.0.1:9", "--key", self.fingerprint, "--take", "handover-note", "--allow", "read")
        for args in (("get", "handover-note"), ("list",), ("trust", *rule)):
            done = subprocess.run([sys.executable, str(ROOT / "frompt"), *args], capture_output=True, text=True,
                                  env={**os.environ, "HOME": str(self.tmp / "me")}, stdin=subprocess.DEVNULL)
            self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)
            self.assertIn("only the policy there counts", done.stderr)
        with unittest.mock.patch.object(frompt.pwd, "getpwuid", side_effect=KeyError), self.assertRaises(frompt.Unchecked):
            frompt.policy_file()

    def test_the_key_comes_from_the_person(self):
        with self.server():
            self.assertIn(f"not SHA256:{'A' * 43}", self.trust(key="SHA256:" + "A" * 43, code=1)[1])

    def test_without_a_key_nothing_is_taken(self):
        with self.server():
            self.trust()
            policy = self.folder() / "policy"
            good = policy.read_text("utf-8")
            for key in ("", "SHA256:", self.fingerprint[:-1], self.fingerprint[7:]):
                policy.write_text(good.replace(f"key: {self.fingerprint}", f"key: {key}"), "utf-8")
                self.assertIn("'SHA256:' and 43 characters", self.refused(code=2))
                self.trust(key=key or " ", code=2)
            with self.assertRaises(frompt.Refused):
                frompt.read_list(self.at, "")

    def test_a_version_seen_once_keeps_its_text(self):
        """The publisher's own key is no reason to take other words under the same number."""
        with self.server():
            self.trust(take="handover-note:1.0.0")
        path = self.edited("two sentences", "ten sentences", "handover-note")
        (self.shop / "index.json").unlink()
        self.sign()
        self.sign()
        with self.server():
            err = self.refused()
            self.assertIn("handover-note 1.0.0 at", err)
            self.assertIn("has another text than the one seen before", err)
            pathlib.Path(re.search(r"delete (\S+)", err).group(1)).unlink()
            self.assertEqual(self.run_it("get", "handover-note")[0].encode(), path.read_bytes())

    def test_one_rule_per_document(self):
        with self.server():
            self.trust()
            self.assertIn("This replaces:", self.trust(take="handover-note:1.0.0")[0])
            policy = self.folder() / "policy"
            self.assertEqual(policy.read_text("utf-8").count("catalog:"), 1)
            policy.write_text("# mine\n\n" + policy.read_text("utf-8").replace(self.at, "https://other.example.org"), "utf-8")
            self.assertIn("already takes handover-note", self.trust(code=1)[1])
            self.trust(take="crystal-ball:1", allow="read")
            self.assertEqual(policy.read_text("utf-8").count("catalog:"), 2)
            self.assertIn("# mine", policy.read_text("utf-8"))

    def test_a_wider_document_is_not_taken(self):
        with self.server():
            self.assertIn("handover-note 1.0.0 asks for save, and --allow stops at read", self.trust(allow="read", code=1)[1])
            self.assertIn("'browse' in allow is not a word of reach", self.trust(allow="browse", code=2)[1])
            self.trust()
            self.assertNotIn("NOT COVERED", self.run_it("list")[0])
            policy = self.folder() / "policy"
            policy.write_text(policy.read_text("utf-8").replace("allow: read, save", "allow: read"), "utf-8")
            self.assertIn("NOT COVERED: it asks for save", self.run_it("list", code=1)[0])
            self.assertIn("asks for save", self.refused())

    def test_what_is_gone_does_not_hide_the_rest(self):
        with self.server():
            self.trust(take="handover-note:1,crystal-ball:1")
            shutil.rmtree(self.shop / "handover-note")
            self.sign()
            out, _ = self.run_it("list", code=1)
            self.assertIn("\nhandover-note:1\n  NOT COVERED: the list has no handover-note:1\n", out)
            self.assertIn("\ncrystal-ball 1.0.0\n", out)
            self.run_it("get", "crystal-ball")
        self.assertEqual(self.run_it("list", code=2)[0].count("NOT COVERED: cannot reach"), 2)

    def test_a_new_version_flows_only_inside_the_rule(self):
        with self.server():
            self.trust()
            self.edited("frompt: 1", "frompt: 1", "handover-note", "1.1.0")
            self.sign()
            self.assertIn("version: 1.1.0", self.run_it("get", "handover-note")[0])
            self.run_it("check", "--fix", self.edited("allow: read, save", "allow: read, save, send", "handover-note", "1.2.0"))
            self.edited("frompt: 1", "frompt: 1", "handover-note", "2.0.0")
            self.sign()
            self.assertIn("handover-note 1.2.0 asks for send", self.refused())

    def test_changed_bytes_are_not_taken(self):
        with self.server():
            self.trust()
        path = self.shop / "handover-note" / FILE
        path.write_bytes(path.read_bytes().replace(b"two sentences", b"ten sentences"))
        with self.static_server(self.shop):
            self.assertIn("not the document that was signed", self.refused())

    def test_an_old_or_expired_or_foreign_list_is_not_taken(self):
        first = self.tmp / "first"
        shutil.copytree(self.shop, first)
        self.sign()
        with self.server():
            self.trust()
            self.run_it("get", "handover-note")
        with self.static_server(first):
            self.assertIn("already seen", self.refused())
        self.run_out()
        with self.server():
            self.assertIn("expired", self.refused())
            self.assertIn("expired", self.trust(code=1)[1])
        self.sign(at="https://frompts.example.org")
        with self.static_server(self.shop):
            self.assertIn("signed for https://frompts.example.org", self.refused())

    def test_silence_is_not_a_yes(self):
        with self.server():
            self.trust()
        self.assertIn("could not check", self.refused(code=2))
        for policy in ("catalog: x\nwhatever\n",
                       f"catalog: /srv/frompts\nkey: {self.fingerprint}\ntake: handover-note\nallow: read, save\n",
                       f"catalog: {self.at}\nkey: {self.fingerprint}\ntake: handover-note, handover-note:1\nallow: read, save\n",
                       f"from: ../x\ncatalog: {self.at}\nkey: {self.fingerprint}\ntake: handover-note\nallow: read, save\n"):
            (self.folder() / "policy").write_text(policy)
            self.assertIn("could not check", self.refused(code=2))

    def test_the_agent_needs_no_right_to_write_beside_the_policy(self):
        """The policy can be out of the agent's reach: get writes only to the folder for its log and what it has seen."""
        with self.server():
            self.trust()
            self.addCleanup(self.folder().chmod, 0o700)
            self.folder().chmod(0o500)
            (self.folder() / "policy").chmod(0o400)
            self.run_it("get", "handover-note")
            state = self.tmp / "me" / ".local" / "state" / "frompt"
            self.assertEqual(sorted(p.name for p in state.iterdir()), ["log", "seen"])
            self.addCleanup((state / "log").chmod, 0o600)
            (state / "log").chmod(0o400)
            self.assertIn("could not check", self.refused(code=2))

    def test_what_somebody_else_wrote_into_the_log_is_told(self):
        log = self.tmp / "me" / ".local" / "state" / "frompt" / "log"
        log.parent.mkdir(parents=True)
        entry = {"at": "now", "id": "note", "version": "1.0.0", "sha256": "0" * 64, "from": chr(27) + "[2J", "take": "note", "allow": "none"}
        log.write_text(json.dumps(entry) + "\n{}\nnonsense\n", "utf-8")
        out, _ = self.run_it("log")
        self.assertNotIn(chr(27), out)
        for said in ("note 1.0.0", "line 2 is damaged", "line 3 is damaged"):
            self.assertIn(said, out)

    def test_plain_files_are_enough(self):
        """Any web host will do; only the page and the short addresses need the server."""
        with self.static_server(self.shop):
            self.trust()
            self.assertIn("id: handover-note", self.run_it("get", "handover-note")[0])


class Names(Case):
    """alice.example.org is a name. A stand-in answers for it."""

    def setUp(self):
        super().setUp()
        for ident in IDS:
            if ident != "handover-note":
                shutil.rmtree(self.shop / ident)
        self.doc = self.edited("ends: task\n", "ends: task\nauthor: alice.example.org\n", "handover-note")
        self.run_it("check", "--fix", self.doc)

    def told(self, text, record="frompt"):
        """The value in the line the command tells you to run."""
        return re.search(rf'slate set {re.escape(record)} "(.+)"', text).group(1)

    def published(self):
        """alice's catalog, signed, with her name leading to it."""
        self.names.vouch({"frompt": self.told(self.sign(code=1)[1])})
        self.sign()

    def test_the_arithmetic(self):
        for public, message, sig in (
                ("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
                 "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
                ("fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
                 "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")):
            public, message, sig = map(bytes.fromhex, (public, message, sig))
            self.assertTrue(frompt.ed25519_ok(public, message, sig))
            self.assertFalse(frompt.ed25519_ok(public, message + b"!", sig))
            self.assertFalse(frompt.ed25519_ok(public, message, sig[:32] + (int.from_bytes(sig[32:], "little") + frompt.ORDER).to_bytes(33, "little")[:32]))

    def test_a_name_has_to_say_so_before_a_list_says_it(self):
        self.assertIn("has no slate", self.sign(code=1)[1])
        self.names.vouch({"email": "alice@example.org"})
        self.assertIn("does not publish this document", self.sign(code=1)[1])
        self.published()
        with self.server():
            out, _ = self.run_it("show", f"{self.at}/handover-note", who="sam")
            self.assertIn("author     alice.example.org, proven", out)
            self.assertIn("NOT PROVEN: nobody was asked", self.run_it("show", "--offline", self.doc, code=2)[0])

    def test_what_cannot_be_remembered_is_not_proven(self):
        """An agent in a sandbox may not write to the home folder. It still gets the rest of the answer."""
        self.published()
        (self.tmp / "sam").mkdir()
        (self.tmp / "sam" / ".local").write_text("a file, so nothing can be written below it", "utf-8")
        with self.server():
            out, _ = self.run_it("show", f"{self.at}/handover-note", who="sam", code=2)
        self.assertIn("NOT PROVEN", out)
        self.assertIn(f"/{FILE}#{digest_of(self.doc)}", out)

    def test_an_expired_or_older_list_proves_nothing(self):
        self.published()
        older = self.tmp / "older"
        shutil.copytree(self.shop, older)
        self.sign()
        with self.server():
            self.assertIn("proven: that domain", self.run_it("show", self.doc, who="sam")[0])
        with self.static_server(older):
            self.assertIn("NOT PROVEN: the list at", self.run_it("show", self.doc, who="sam", code=1)[0])
            out, err = self.run_it("list", "alice.example.org", who="sam", code=1)
            self.assertIn("older than number 2, already seen", err)
            self.assertNotIn("handover-note", out)
        self.run_out()
        with self.static_server(self.shop):
            out, _ = self.run_it("show", self.doc, who="sam", code=1)
            self.assertIn("NOT PROVEN: the list of", out)
            self.assertIn("expired", out)
            for whose in ("alice.example.org", self.at):
                out, err = self.run_it("list", whose, who="sam", code=1)
                self.assertIn("expired", err)
                self.assertNotIn("handover-note", out)

    def test_one_document_and_no_catalog(self):
        address = f"{self.at}/handover-note/{FILE}"
        record = self.told(self.run_it("check", self.doc, "--vouch", address)[0], "frompt.handover-note")
        self.assertEqual(record, f"{address}#{digest_of(self.doc)}")
        self.names.vouch({"frompt.handover-note": record})
        with self.static_server(self.shop):
            self.assertIn("proven", self.run_it("show", address)[0])
            self.assertIn(record, self.run_it("list", "alice.example.org")[0])
            self.assertIn("names no catalog", self.run_it("trust", "alice.example.org", "--take", "handover-note", "--allow", "read", code=1)[1])
        copy = self.tmp / "copy.frompt.md"
        shutil.copy(self.doc, copy)
        self.assertIn("proven", self.run_it("show", copy)[0])
        copy.write_text(copy.read_text("utf-8").replace("One page", "Ten pages"), "utf-8")
        self.assertIn("NOT PROVEN: alice.example.org does not publish this document", self.run_it("show", copy, code=1)[0])
        self.names.vouch({"frompt.other-note": record})
        with self.static_server(self.shop):
            self.assertIn("other-note: the document there is handover-note", self.run_it("list", "alice.example.org")[0])

    def test_an_author_is_a_claim_until_that_name_was_asked(self):
        self.published()
        with self.server():
            self.assertIn("handover-note 1.0.0, by alice.example.org\n", self.run_it("list", "alice.example.org")[0])
            self.assertIn("handover-note 1.0.0, says it is by alice.example.org\n", self.run_it("list", self.at)[0])
            self.assertIn(b'Says it is by <a href="https://alice.example.org/">', ask(self.at)[2])
            self.assertIn("handover-note 1.0.0, by alice.example.org\n", self.trust()[0])
            self.assertIn("handover-note 1.0.0, by alice.example.org\n", self.run_it("list", who="sam")[0])

    def test_a_record_leads_to_the_web_or_nowhere(self):
        """What somebody writes on their slate never opens a file on this machine, and never reaches the terminal as it is."""
        for value in (f"{self.doc}#{digest_of(self.doc)}", "/dev/zero", "https://example.org/" + chr(27) + "[2J#" + digest_of(self.doc)):
            self.names.vouch({"frompt.handover-note": value}, date=int(time.time() * 1e6))
            out, err = self.run_it("list", "alice.example.org")
            self.assertIn("must be an address with its digest", out)
            self.assertNotIn(chr(27), out + err)
        self.names.vouch({"frompt": "/srv/frompts SHA256:" + "A" * 43}, date=int(time.time() * 1e6))
        self.assertIn("must be a catalog's address", self.run_it("list", "alice.example.org", code=1)[1])

    def test_nobody_publishes_in_somebody_elses_name(self):
        self.published()
        theirs = self.tmp / "bobs-shop"
        shutil.copytree(self.shop, theirs, ignore=shutil.ignore_patterns("index.json*", "key.pub"))
        copy, bob = theirs / "handover-note" / FILE, {"folder": theirs, "at": "https://bob.example.org", "who": "bob"}
        with self.server():
            self.sign(**bob)
            shutil.rmtree(theirs / "handover-note")
            (theirs / "index.json").unlink()
            (theirs / "handover-note").mkdir()
            copy.write_text(self.doc.read_text("utf-8").replace("One page", "Ten pages"), "utf-8")
            self.assertIn("does not publish this document", self.sign(code=1, **bob)[1])

    def test_a_name_leads_only_to_the_web(self):
        """Not to a service on the reader's own machine. This is the rule of the command itself; the other tests relax it."""
        key = "SHA256:" + "A" * 43
        for place in ("http://127.0.0.1:8700", "http://example.org", "https://example.org/?do=it", "https://example.org/#x", "file:///etc/hosts"):
            with unittest.mock.patch.object(frompt, "ask_name", return_value={"frompt": f"{place} {key}"}):
                with self.assertRaisesRegex(frompt.Refused, "must be a catalog's address"):
                    frompt.catalog_of("alice.example.org")
        with unittest.mock.patch.object(frompt, "ask_name", return_value={}):
            for at, advice in (("http://127.0.0.1:8700", "leave the author line out"), ("https://example.org", "slate set frompt")):
                with self.assertRaisesRegex(frompt.Refused, advice):
                    frompt.check_claim({"id": "x", "version": "1.0.0", "author": "alice.example.org"}, "0" * 64, at, key)

    def test_a_name_that_changed_its_mind_is_heard_at_the_next_signing(self):
        self.published()
        self.names.vouch({"email": "alice@example.org"}, date=2000)
        self.assertIn("does not publish this document", self.sign(code=1)[1])

    def test_at_a_new_address_the_name_has_to_say_so_again(self):
        self.published()
        err = self.sign(at="https://frompts.example.org", code=1)[1]
        self.assertIn(f"still leads to {self.at}, which does not answer", err)
        self.assertIn('slate set frompt "https://frompts.example.org SHA256:', err)
        self.names.silence()
        self.sign(at="https://frompts.example.org", code=2)

    def test_a_signed_list_can_be_renewed_while_the_name_is_silent(self):
        self.published()
        self.names.silence()
        self.assertIn("that name did not answer now", self.sign()[1])
        self.edited("frompt: 1", "frompt: 1", "handover-note", "1.1.0")
        self.sign(code=2)

    def test_a_list_nobody_signed_settles_nothing(self):
        self.published()
        self.names.silence()
        (self.shop / "index.json.sig").write_bytes(b"nothing")
        self.sign(code=2)

    def test_a_server_cannot_speak_for_the_name(self):
        self.published()
        self.names.vouch({"frompt": f"{self.at} SHA256:{'A' * 43}"}, lie=f"https://mallory.example.org SHA256:{'B' * 43}", date=2000)
        self.assertIn("is not signed by alice.example.org", self.run_it("list", "alice.example.org", code=1)[1])

    def test_an_answer_that_is_no_slate_is_refused(self):
        self.published()
        good = json.loads(self.names.slates["alice.example.org"])
        record = good["records"][0]
        for wrong in ([], "no", {"v": 2}, {**good, "v": 3}, {**good, "domain": "mallory.example.org"}, {**good, "pubkey": 7},
                      {**good, "records": [{**record, "ts": float("inf")}]}, {**good, "records": [{**record, "t": 5}]},
                      {**good, "records": [record, record]}):
            self.names.slates["alice.example.org"] = json.dumps(wrong).encode()
            err = self.run_it("list", "alice.example.org", code=1)[1]
            self.assertRegex(err, "^refused: .*(not a slate|not the slate|not in protocol 2|stands there twice)", str(wrong)[:80])

    def test_an_old_record_or_another_owner_is_noticed(self):
        self.published()
        value = json.loads(self.names.slates["alice.example.org"])["records"][0]["v"]
        self.names.vouch({"frompt": value}, date=999)
        self.assertIn("older record", self.run_it("list", "alice.example.org", code=1)[1])
        self.names.vouch({"frompt": value}, seed=b"m" * 32, date=3000)
        self.assertIn("another identity than before", self.run_it("list", "alice.example.org", code=1)[1])

    def test_a_name_leads_to_what_its_owner_publishes(self):
        self.published()
        with self.server():
            out, _ = self.run_it("list", "alice.example.org")
            self.assertIn(f"{self.at}/handover-note/{FILE}#sha256:", out)
            self.assertNotIn(sentence_of(self.doc), out)

    def trust(self, **how):
        return self.run_it("trust", "alice.example.org", "--take", "handover-note:1", "--allow", "read, save", answer="y", who="sam", **how)

    def test_a_name_that_is_silent_is_not_a_yes_and_a_changed_mind_is_a_no(self):
        self.published()
        with self.server():
            self.trust()
            self.assertIn("from: alice.example.org", (self.folder("sam") / "policy").read_text("utf-8"))
            self.assertIn("covers it (alice.example.org)", self.run_it("get", "handover-note", who="sam")[1])
            self.names.silence()
            self.assertEqual(self.run_it("get", "handover-note", who="sam", code=2)[0], "")
            self.names.vouch({"email": "alice@example.org"}, date=5000)
            self.assertIn("no longer names", self.run_it("get", "handover-note", who="sam", code=1)[1])
            self.assertIn("NOT COVERED: alice.example.org no longer names", self.run_it("list", who="sam", code=1)[0])

    def test_a_stolen_key_stops_working_when_the_name_says_so(self):
        self.published()
        stolen = self.tmp / "stolen"
        shutil.copytree(self.shop, stolen)
        with self.server():
            self.trust()
        for name in ("signing-key", "signing-key.pub"):
            (self.folder() / name).rename(self.tmp / name)
        out = self.sign(code=1)[1]
        self.assertIn("names another key for", out)
        self.names.vouch({"frompt": self.told(out)}, date=2000)
        with self.server(stolen):
            self.assertIn("no longer names", self.run_it("get", "handover-note", who="sam", code=1)[1])
        self.sign()
        with self.server():
            self.assertIn("This replaces:", self.trust()[0])
            self.assertEqual((self.folder("sam") / "policy").read_text("utf-8").count("from: alice.example.org"), 1)
            self.run_it("get", "handover-note", who="sam")


if __name__ == "__main__":
    unittest.main()
