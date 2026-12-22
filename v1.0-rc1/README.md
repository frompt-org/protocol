# frompt

A frompt is a plain text file that one person writes and another person's AI agent adopts for a while: a job, a rule, or a role.

Nothing has to be installed first. A person reads the file to its end, finds a sentence there, and sends that sentence to their agent together with the file's address. The agent says that it has adopted the file, and lets go when the work is done or the person says `disown`. If the file may touch anything, its address carries a digest, and the agent first checks that it got the same bytes.

This is version 1.0, release candidate 1. Its source is at https://github.com/frompt-org, and so is the place for questions.

## Try one

**In any chat.** Read [the-elephant](examples/the-elephant/1.0.0.frompt.md) to its end. Copy its whole text into a conversation that has been going round in circles, and send the sentence you found there as your next message. This works with every frompt that says `allow: none`.

**With an agent that opens addresses**, such as Claude Code or Codex. Serve the examples from this folder:

```
./frompt sign examples --at http://127.0.0.1:8700 --new-key
./frompt serve examples
```

Open http://127.0.0.1:8700/ and read a document to its end. Then send its line to an agent on the same machine, as a message of its own:

```
i-want-to-hear-it-from-my-worst-customer-first http://127.0.0.1:8700/one-star-review
```

It answers `ADOPTED: one-star-review v1.0.0`. Now show it something you made.

An agent that works in this folder can also take the file itself. Then there is no server: send the same sentence with `examples/one-star-review/1.0.0.frompt.md` as the address.

## Why not paste a link and say "do this"?

You can. But then nothing says what the text may touch, whether your agent read the same text as you, whether it is in force, or how to end it. A frompt answers each of these in a place both of you can see:

- **What it may touch** is in its header, and the rules your agent reads are computed from that header.
- **The same text** is proven by a digest in the address.
- **In force or not** is one line, `ADOPTED:` or `ENDED:`, and you can say `disown` at any time.
- **Who stands behind it** is a name you can check, if the author gave one.

A link alone does nothing: your agent tells you what the document is, and carries on.

## What is here

| | |
|---|---|
| [docs/use-one.md](docs/use-one.md) | Adopt one, see that it is in force, end it |
| [docs/write-one.md](docs/write-one.md) | Write one: a promise, four choices, a sentence |
| [docs/your-name.md](docs/your-name.md) | Put your name on it with SLATE |
| [docs/publish.md](docs/publish.md) | Sign and serve a catalog |
| [docs/unattended.md](docs/unattended.md) | Let a scheduled job take one up |
| [examples/](examples/README.md) | Eight frompts, two for each kind of promise |
| [SPEC.md](SPEC.md) | The rules, complete |
| [AGENTS.md](AGENTS.md) | For an agent that installs or deploys this |
| `frompt` | The command and the server: one file, Python 3.9 or newer, no packages |

## The command

Adopting a frompt needs no command. Writing, publishing, checking a name and unattended jobs do. The guides write `frompt`: copy the file to a folder on your PATH, or write `./frompt` in this folder.

| | |
|---|---|
| `show ADDRESS` | what a document promises and may touch, who wrote it, and its complete address. `--full` prints the document itself, `--offline` does not ask the author's domain |
| `list [NAME]` | what a name or a catalog publishes; alone, what your own policy covers |
| `new ID --promise KIND` | starts a document: `make`, `judge`, `behave` or `experience`. `--folder` puts it into a catalog |
| `check FILE` | is it well formed? `--fix` writes the opening and the closing, `--vouch ADDRESS` prints your record |
| `sign FOLDER --at ADDRESS` | makes a folder a catalog. `--new-key` makes your signing key, `--key FILE` uses another one, `--days N` makes a list that lasts longer or shorter than 30 days |
| `serve FOLDER` | serves it to this machine on port 8700. `--port` and `--host` change that |
| `trust NAME --take IDS --allow WORDS` | adds somebody to your policy for unattended jobs, after asking you. `--key` is for a catalog without a name |
| `get ID` | prints a document your policy covers |
| `log` | what `get` has handed out |

It exits with 0 when done, 1 when refused, and 2 when it could not check. Treat 2 like 1.

## What it does not do

It is consent, not a sandbox. What a frompt may touch is an instruction that a model follows, and a model can fail to. What must never happen has to be impossible on your side: the permissions of the program your agent runs in, a container, an account without the rights. The limits are listed in [SPEC.md, section 8](SPEC.md#8-what-this-does-not-do).
