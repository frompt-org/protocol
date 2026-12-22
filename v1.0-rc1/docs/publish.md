# Publish a catalog

## The folder

```
frompts/
  handover-note/1.0.0.frompt.md
  handover-note/1.1.0.frompt.md
  repro-first/1.0.0.frompt.md
```

## Sign it

```
frompt sign frompts --at https://frompts.example.org --new-key
```

```
signed 3 documents for https://frompts.example.org
  list 1, good until 2027-01-21T09:00:00Z
  key  SHA256:7CVZc/kB9vhreUGs/pcdLCCQJZz7Y8cubFqF8DkCQzs
To let your name lead here:  slate set frompt "https://frompts.example.org SHA256:7CVZc/kB9vhreUGs/pcdLCCQJZz7Y8cubFqF8DkCQzs"
```

This checks every document, writes `index.json` with their digests, signs it, and puts the public key beside it. The private key stays in `~/.config/frompt/signing-key`, without a passphrase, and is never needed by the server. The next time `frompt sign frompts` is enough, because the address is remembered. If you keep your key somewhere else, name it with `--key FILE` every time. On a second computer, bring the key along: `--new-key` would make another one there. Whoever trusts your catalog knows it by its key, so the command does not switch to another one unless you say so.

The last line matters only if you have a name. If a document has an `author` line, the command stops the first time, because the name does not lead to this catalog yet, and shows you the `slate set` line to run. Run it, and then the same command again. [your-name.md](your-name.md) explains why. The name is asked again at every signing. If it does not answer, what it vouched for before stays in the list.

## Serve it

```
frompt serve frompts
```

serves it on `127.0.0.1:8700`. `--port` picks another port, but the addresses in the list stay the ones you signed. So if you want to open that port directly, sign for it first.

To put it on the web, let the web server that holds your certificate forward to it. In Caddy, which gets the certificate by itself, this is all:

```
frompts.example.org {
    reverse_proxy 127.0.0.1:8700
}
```

Then look at it as others do, from another machine:

```
frompt list https://frompts.example.org
```

The server only reads: it holds no private key, takes no uploads and keeps no record of who asked. It refuses to start on a document that is not the one you signed. While it runs it hands out the texts it checked at the start, so a file that is changed afterwards reaches nobody. Somebody who can write to its folder could put a list and a key of their own there. Whoever asks your name, or got your key from you, notices that.

| Address | Gives |
|---|---|
| `/` | a page for people, with every address complete |
| `/handover-note` | the short address: the newest release |
| `/handover-note/1.0.0.frompt.md` | the exact address: that version, the same bytes for as long as it is served |
| `/index.json`, `/index.json.sig`, `/key.pub` | the list, its signature, the key |

You do not need this server. The folder is plain files, and any web server can hand them out; only the page and the short addresses are missing then. Sign it for the address it has there, because a list is good for that one address and is refused at any other.

## Keep it

- **Change a text:** copy the file to its new version number, such as `1.1.0.frompt.md`. Change the text and the `version` in the header, run `frompt check --fix` on it, and sign again. A published version never changes.
- **Take one back:** delete the file and sign again. The command names every version it takes back, so you notice a file that is missing by mistake. The list remembers it, so that version number can never return with another text. For this, `index.json` has to stay in the folder. If you lose it, fetch it back from your server before you sign again.
- **Renew:** a list is good for 30 days, or for as many as you say with `--days`. Sign again before that, by hand or on a schedule. A running server picks the new list up by itself. If the list runs out, exact addresses go on, and all that relies on the list stops until you sign again: short addresses, `frompt list`, unattended jobs and the proof of your name.

The sentences never appear on the page or in the list. Whoever wants to adopt one has to open the document.
