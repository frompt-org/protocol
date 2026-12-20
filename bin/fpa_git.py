#!/usr/bin/env python3
"""fpa_git -- read a catalog out of any git repository.

A catalog is a directory: index.json, index.json.sig and prompts/<id>/<version>.frompt.md.
Any git server can hold one: a hosted forge, a self-hosted one, a bare repository on an
SSH host, a path on disk. This module reaches it with git itself, so the server needs
no API, and the reader needs no credential these tools know about: git's own
credential helpers and SSH keys decide who may read, and the server enforces it.

    git+https://git.example.com/team/frompts.git[@ref]
    git+ssh://git@git.example.com/team/frompts.git[@ref]
    git+file:///srv/git/frompts.git[@ref]

The ref is a branch or a tag (a commit id works where the server allows fetching
one); without it, the repository's default branch. A ref may contain '/', so a
document inside a catalog is named <catalog>::<path> rather than <catalog>/<path>.

The catalog is fetched once into a bare cache under .fpa/git/, and every file is read
from that one commit with `git cat-file`: the manifest and the documents it vouches
for come from the same tree, and no checkout, filter or line-ending conversion ever
touches the bytes (T1, M8).

Command line, for fp-verify:

    fpa_git.py fetch <catalog> <root>                   # fetch; print the commit
    fpa_git.py cat   <catalog> <root> <commit> <path>   # exact bytes on stdout

Exit: 0 done; 2 cannot read (malformed address, unreachable, refused, missing file).
Exit 2 means "cannot check": the caller fails closed.
"""
import hashlib
import os
import pathlib
import re
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

SCHEMES = ("https", "http", "ssh", "git", "file")
TIMEOUT = 120


class GitSourceError(Exception):
    """The catalog could not be read -- the caller must fail closed."""


def is_git(source):
    return source.startswith("git+")


def split_document(source):
    """<catalog>::<path> -> (catalog, path). Looks for '::' only after the host, so
    an IPv6 literal such as [::1] is never mistaken for the separator."""
    scheme_end = source.find("://")
    if scheme_end < 0:
        raise GitSourceError(f"not a git address: {source!r}")
    after = scheme_end + 3
    slash = source.find("/", after)
    cut = source.rfind("::", slash if slash >= 0 else len(source))
    if slash < 0 or cut < 0:
        raise GitSourceError(f"a document in a git catalog is named <catalog>::<path> -- got {source!r}")
    return source[:cut], source[cut + 2:]


def parse(source):
    """git+<url>[@<ref>] -> (url, ref). The ref follows the last '@' in the path, so a
    user name in the host part (ssh://git@host/...) is never read as a ref."""
    if not is_git(source):
        raise GitSourceError(f"not a git address: {source!r}")
    parts = urlsplit(source[len("git+"):])
    if parts.scheme not in SCHEMES:
        raise GitSourceError(
            f"git addresses are git+<scheme>://... with scheme {', '.join(SCHEMES)}; "
            f"got {source!r}. For an scp-style host:path, write git+ssh://user@host/path")
    if parts.password:
        raise GitSourceError(
            "refusing a git address that carries a password: it would be written to "
            "fpa.registered and printed in every record. Let git supply it -- a credential "
            "helper or an SSH key.")
    if parts.query or parts.fragment:
        raise GitSourceError(f"a git address takes no query or fragment: {source!r}")
    path, ref = parts.path, ""
    if "@" in path:
        path, ref = path.rsplit("@", 1)
        if not ref:
            raise GitSourceError(f"empty ref after '@' in {source!r}")
    if not path.strip("/"):
        raise GitSourceError(f"no repository path in {source!r}")
    if ref and (ref.startswith(("-", "/")) or ref.endswith(("/", ".", ".lock")) or ".." in ref
                or re.search(r"[\x00-\x20~^:?*\[\\]", ref)):
        raise GitSourceError(f"not a usable ref: {ref!r}")
    if parts.scheme != "file" and not parts.hostname:
        raise GitSourceError(f"no host in {source!r}")
    return urlunsplit((parts.scheme, parts.netloc, path, "", "")), ref


def cache_dir(url, ref, root):
    key = hashlib.sha256(f"{url}\n{ref}".encode()).hexdigest()[:16]
    return pathlib.Path(root) / ".fpa" / "git" / key


def _git(args, cwd, timeout=TIMEOUT):
    env = dict(os.environ)
    # An agent cannot answer a password prompt: a missing credential must fail, not hang.
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    # Only the transports an address may name; never ext:: or anything a URL could smuggle in.
    env["GIT_ALLOW_PROTOCOL"] = ":".join(SCHEMES)
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                              timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except FileNotFoundError as exc:
        raise GitSourceError("git is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitSourceError(f"git timed out after {timeout}s") from exc


def _reason(proc):
    # git's first line names the cause (Permission denied, Host key verification
    # failed, repository not found); the lines after it are generic advice.
    lines = [l.strip() for l in proc.stderr.decode("utf-8", "replace").splitlines() if l.strip()]
    return lines[0] if lines else f"exit {proc.returncode}"


def fetch(source, root):
    """Fetch the catalog's ref into its cache; return the commit id fetched."""
    url, ref = parse(source)
    d = cache_dir(url, ref, root)
    if not (d / "HEAD").exists():
        d.mkdir(parents=True, exist_ok=True)
        proc = _git(["init", "--bare", "--quiet"], cwd=d)
        if proc.returncode != 0:
            raise GitSourceError(f"cannot create the cache at {d}: {_reason(proc)}")
    proc = _git(["fetch", "--quiet", "--no-tags", "--depth", "1", url, ref or "HEAD"], cwd=d)
    if proc.returncode != 0:
        raise GitSourceError(f"git could not fetch {source}: {_reason(proc)}")
    proc = _git(["rev-parse", "--verify", "FETCH_HEAD^{commit}"], cwd=d)
    if proc.returncode != 0:
        raise GitSourceError(f"{source} fetched nothing usable: {_reason(proc)}")
    return proc.stdout.decode().strip()


def cat(source, root, commit, path):
    """Exact bytes of <path> at <commit>, from the cache -- no network."""
    url, ref = parse(source)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit or ""):
        raise GitSourceError(f"not a commit id: {commit!r}")
    if path.startswith("/") or "\x00" in path or ".." in path.split("/"):
        raise GitSourceError(f"not a path inside the catalog: {path!r}")
    proc = _git(["cat-file", "blob", f"{commit}:{path}"], cwd=cache_dir(url, ref, root))
    if proc.returncode != 0:
        raise GitSourceError(f"{path} is not in {source} at {commit[:12]}")
    return proc.stdout


def read(document, root, commit=None):
    """Exact bytes of <catalog>::<path>. With a commit, read what was already fetched
    (and verified); without one, fetch first."""
    catalog, path = split_document(document)
    return cat(catalog, root, commit or fetch(catalog, root), path)


def main(argv):
    try:
        if len(argv) == 4 and argv[1] == "fetch":
            print(fetch(argv[2], argv[3]))
            return 0
        if len(argv) == 6 and argv[1] == "cat":
            sys.stdout.buffer.write(cat(argv[2], argv[3], argv[4], argv[5]))
            return 0
        print(__doc__, file=sys.stderr)
        return 2
    except GitSourceError as exc:
        print(f"fpa_git: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
