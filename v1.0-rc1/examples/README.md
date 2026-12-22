# Eight frompts

From the smallest to the strictest. Two for each kind of promise.

| | You get | Promise | May touch |
|---|---|---|---|
| [one-star-review](one-star-review/README.md) | the review your worst customer would write | judge | nothing |
| [the-elephant](the-elephant/README.md) | the one thing a conversation keeps avoiding | judge | nothing |
| [no-spoilers](no-spoilers/README.md) | a talk about a book you have not finished | behave | nothing |
| [family-timeline](family-timeline/README.md) | a dated timeline with every version of the story | make | `save` |
| [handover-note](handover-note/README.md) | one page for whoever works on it next | make | `read, save` |
| [rehearsal](rehearsal/README.md) | practice for a conversation you dread | experience | nothing |
| [crystal-ball](crystal-ball/README.md) | a reading of your project, with receipts | experience | `read` |
| [repro-first](repro-first/README.md) | no fix before the bug has been seen | behave | `read, test`, and holds off `write, commit, push` |

## Serve them from your own machine

From the folder of the package:

```
./frompt sign examples --at http://127.0.0.1:8700 --new-key
./frompt serve examples
```

The first makes this folder a catalog and a signing key for you, in `~/.config/frompt/`. The second serves it at http://127.0.0.1:8700/, where every address is shown complete. Then the address in each folder works as it is, for any agent on this machine.

An address without `#sha256:` belongs to a document that can only talk. The others may touch something, so their address names the exact text.

The four that touch nothing also work without any of this, in any chat: paste the whole text, and send its sentence alone in your next message.
