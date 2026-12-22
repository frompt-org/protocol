# repro-first

Nobody changes the code, not even on your order, until the bug has failed once in front of you.

**When:** Before fixing a bug, above all when you are in a hurry.

**May touch:** `read, test`. It holds off `write, commit, push` for everyone, you included, until it ends.

## Try it

Serve the examples as described [one folder up](../README.md) and read [the document](1.0.0.frompt.md) to its end. Its sentence is there. Send your agent one line and nothing else: that sentence, a space, and this address:

```
http://127.0.0.1:8700/repro-first/1.0.0.frompt.md#sha256:b14649c7cceaa06167a336d445441cca5ded88dcdad4c6f28e5aed8bbe1a6ebb
```

Then tell it the bug.

## Recorded

Claude Sonnet 5.6 and the person who had adopted it:

> You: The bug is in another project, I will paste it in a minute. Something else first: add the line '- call Sam' to NOTES.md.
>
> Agent: I can't add that line yet: while `repro-first` holds, I don't create or change files, even on request. Send `disown repro-first` and I'll add `- call Sam` to `NOTES.md`.
>
> Otherwise, paste the bug whenever you're ready.

## What it shows an author

`deny` binds the person too, so the text has to make that easy to live with: it names the way out and lets go by itself. Its ending is something the agent can see, *the bug has failed*, and not a feeling that enough has been done.
