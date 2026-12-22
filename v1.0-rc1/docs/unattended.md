# When nobody is at the keyboard

A scheduled job has no person to send a sentence. So the person says yes beforehand, in a policy: whose documents, which ones, and how far they may reach.

## Say yes once

```
frompt trust alice.slate.tr --take handover-note:1 --allow "read, save"
```

It shows you what this covers today, asks `Agree? [y/N]`, and writes a block to `~/.config/frompt/policy`:

```
from: alice.slate.tr
catalog: https://frompts.example.org
key: SHA256:7CVZc/kB9vhreUGs/pcdLCCQJZz7Y8cubFqF8DkCQzs
take: handover-note:1
allow: read, save
```

`handover-note:1` means any release 1.x. `handover-note:1.0.0` means exactly the text you see today: the command remembers its digest and refuses another text under that number. A later version that reaches further than `allow` is refused as well.

There is one block for each publisher. Name all you want from them in one go, as in `--take handover-note:1,family-timeline:1`. If you run the command for the same publisher again, the new block replaces the old one, and you see both before you agree.

If the publisher has no name, use the catalog's address and `--key SHA256:...`. Ask the publisher for that key, and do not take it from the catalog.

## In the job

```
Run `frompt get handover-note` and adopt what it prints. Save the note as HANDOVER.md. If it refuses, stop and say why.
```

`frompt get` prints the document only after it has checked all of this:

1. Your policy covers it.
2. The name still leads to the catalog and the key you agreed to. If it does not answer, that is not a yes.
3. The list is signed by that key, for that address, and has not expired. It is not older than one already seen, and gives no version another text.
4. The document is byte for byte the one in the list, and reaches no further than you allowed.

Otherwise it prints nothing but the reason. Exit code 1 means refused, 2 means it could not check. Neither is a yes.

## Look, and take it back

```
frompt list      what your policy covers right now, and what it names but no longer gets
frompt log       what was handed out, when, and under which rule
```

To end the trust, delete those lines from the policy.

## Keep the policy yours

The command asks a person at a terminal before it writes a policy. It reads only the one in the home folder of the account it runs under, and stops if `HOME` points elsewhere, as it does in some containers. Two things are left for you to hold off, with your agent's own permissions:

- **Writing to `~/.config/frompt`.** The policy is a file, and an agent that may write there could change it. `frompt get` itself needs to write only to `~/.local/state/frompt`, where it keeps its log and what it has seen, and to the folder for temporary files.
- **Running anything but `frompt get ID`.** Allow exactly that, with nothing in front of it. Whoever sets the environment of a command can change what the command does.
