# Use one

## 1. Read it to its end

Open its address in a browser, or in a terminal with `frompt show --full ADDRESS`. The top says what you would get:

```
promise: Nobody changes the code, not even on your order, until the bug has failed once in front of you.
allow: read, test
deny: write, commit, push
ends: when the bug has failed once in front of your pilot
```

`promise` is what it does for you. `allow` is all it may touch. `deny` is what stays off for everyone, you included. `ends` is when it lets go. The pilot is you.

You will read the same text as your agent, and there is nothing else. The sentence is in the last section, so that whoever sends it has had the chance to read the rest.

## 2. Send the line, and nothing else

The sentence, a space, the address:

```
i-want-to-see-it-fail-before-anyone-fixes-it https://frompts.example.org/repro-first/1.0.0.frompt.md#sha256:...
```

The part after `#` is the digest, a fingerprint of the exact text. You do not have to compute it: a catalog's page shows each address complete, and so does `frompt show ADDRESS`. If the document says `allow: none`, it can only talk, and its address without the digest is enough. Then you rely on whoever serves it to hand your agent the text you read.

The address may also be a file that your agent can open, such as `prompts/repro-first.frompt.md#sha256:...`. Then no server is involved, and a team can keep its frompts in the repository they work in.

An agent that can open addresses and run a command, such as Claude Code or Codex, can take up any frompt. **A chat that opens no addresses** can take up those that say `allow: none`: copy the whole text of the document, paste it as a message, and send the sentence alone in the next one.

Give the work in your next message. When the line and the work arrive together, an agent may start on the work and never open the address.

## 3. Look for ADOPTED

```
ADOPTED: repro-first v1.0.0
```

Without that line, count on nothing: your agent may follow all of it, a part, or none. Send the line again, alone, or write `disown repro-first`.

If the header names a `voice`, the replies of that character begin with its name, such as `seer>`. To talk to the agent itself in between, begin your message with `shell>`.

## 4. End it

It ends as its header says. To end it at once:

```
disown repro-first
```

`disown all` ends everything you adopted. The agent answers `ENDED: repro-first v1.0.0`.

## When something looks off

| You see | It means | Do this |
|---|---|---|
| It describes the document and does nothing | You sent the address without the sentence | Nothing is wrong. Send the line if you want it. |
| No `ADOPTED:` line | You cannot count on it | Send the line again, alone, or say "open the address first". |
| It asks for the digest | This document may touch something, so the address must name the exact text | Copy the complete address from the catalog's page, or run `frompt show`. |
| It says the digest differs | The text is not the one the address names | Do not adopt it. Run `frompt show` on the same address: it tells you whether the text has changed or the digest was damaged on its way. |
| It cannot open the address | `127.0.0.1` is your own machine, and a chat in a browser runs on another one | Use an agent on your machine, a document that is on the web, or paste the text as above. |
| It adopts, but misses half of the text | Its web tool may have handed it a summary | Send the address with the digest. Then it has to fetch the text itself. |
| It cannot compute a digest | Many chats in a browser cannot | Use a document with `allow: none` there, or an agent that can run a command. |
| It leaves a step out and tells you | The text asked for something its header does not allow | That is the rule working. Ask yourself why the text wanted it. |
| It answers that `disown` lifts this | You ordered something the document holds off | That is what you adopted it for. Disown it if you mean it. |
| It drifts after a long conversation | Agents forget | Say "read repro-first again", or disown it and send the line again. |

## Who wrote it?

If the header has an `author` line, that is a claim until somebody checks it. `frompt show ADDRESS` asks the author's domain and prints `proven` or `NOT PROVEN`. A name tells you who stands behind the text. It is no reason to adopt it.

## Make the check your own rule

The request to compare the digest stands in the document. Whoever hands out another text can leave it out. If your agent can run commands, give it this rule, in the file where you keep your own instructions, such as `CLAUDE.md` or `AGENTS.md`, or at the start of a conversation:

```
When I send a line with an address that ends in #sha256:, run `frompt show --full` on that address and follow only what it prints. If it refuses, stop and tell me why.
```

The command fetches the text once, compares it, checks that the opening is the one its header gives, and prints nothing if anything is wrong.
