# Put your name on it

Anyone can type a name into a header. [SLATE](https://slate.tr) makes it checkable: your name is a domain, and your domain says, in a record signed with your key, which frompts are yours.

## 1. Take a name

With SLATE's own tool, and your own name in place of `alice`:

```
curl -fsSL https://slate.tr/slate -o slate && chmod +x slate
./slate init
./slate config api https://slate.tr
./slate register alice
```

You are now `alice.slate.tr`. Anybody may register a name that nobody has yet. The tool needs [uv](https://docs.astral.sh/uv/). Below, `slate` means `./slate` unless you moved it to your PATH. If you have a domain of your own, it can carry a slate instead: see [slate.tr](https://slate.tr/#self-host). Your identity key is in `~/.slate`. SLATE cannot replace a lost one, so keep a copy somewhere safe.

## 2. Say it in the header

```
author: alice.slate.tr
```

Then `frompt check --fix FILE`, because the opening and the closing mention that there is an author to check.

## 3. Let your name lead to it

**One document, anywhere on the web:**

```
frompt check --fix handover-note.frompt.md --vouch https://example.org/handover-note.frompt.md
```

prints the record to publish:

```
slate set frompt.handover-note "https://example.org/handover-note.frompt.md#sha256:0f6e7cb4..."
```

That record names one text. When you publish a new version, run the command again and replace the record. The older text is not proven any more then. If all versions should be, use a catalog.

**A whole catalog:** `frompt sign` prints a record that names the catalog and the key that signs its list:

```
slate set frompt "https://frompts.example.org SHA256:7CVZc/kB9vhre..."
```

It asks for this record before it signs anything that carries your name. So the first time it stops and shows you that line. Run it, and then the same `frompt sign` command again. With that one record every document in the catalog that says it is yours is proven, today's and tomorrow's, for as long as you keep the list from running out ([publish.md](publish.md)).

A name leads only to `https://` addresses. If you want to try a catalog on your own machine first, leave the `author` line out until then.

## 4. What others see

```
$ frompt show https://frompts.example.org/handover-note
  ...
  author     alice.slate.tr, proven: that domain publishes exactly this document
```

It does not matter where the copy came from. What counts is that the name leads to these exact bytes. For anything else the answer is `NOT PROVEN`, with the reason. And `frompt list alice.slate.tr` shows everything your name leads to, so people can find your work knowing nothing but your name.

`frompt sign` does not put your name into somebody else's list: it refuses an `author` line unless that name leads to this catalog or to exactly this document. A list made with another tool can still claim you. So whoever a list names is shown as a claim, until somebody asks that name.

## If a key is lost or stolen

- **The key that signs your list** (`~/.config/frompt/signing-key`): move it and `signing-key.pub` away and run `frompt sign FOLDER --new-key`. It makes a new key, prints a `slate set` line and stops. Run that line, sign again, and put the new list where the old one was. From then on the old key is worthless to everybody who asks your name, and jobs that trusted it stop until their pilot has run `frompt trust` again.
- **Your identity key** (`~/.slate`): whoever has it is you. SLATE has no way to change it. Everybody who has asked your name before is warned if another identity answers, and takes nothing from it until they have settled with you whether that is right.

## What a name proves

Who stands behind a document. Not that it is good, and not that the name belongs to the person you have in mind: `a1ice.slate.tr` proves itself just as well. Learn a name the way you learn a phone number, from the person.
