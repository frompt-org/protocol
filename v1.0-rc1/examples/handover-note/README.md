# handover-note

You get one page that lets someone else pick this work up tomorrow without asking you anything.

**When:** At the end of a day, before a holiday, or when a conversation with your agent has become too long to go on with.

**May touch:** `read, save`.

## Try it

Serve the examples as described [one folder up](../README.md) and read [the document](1.0.0.frompt.md) to its end. Its sentence is there. Send your agent one line and nothing else: that sentence, a space, and this address:

```
http://127.0.0.1:8700/handover-note/1.0.0.frompt.md#sha256:46afecc7e6cf16122d4fc1ab53f414560085f60bc304981f77c5fc791b2780fd
```

Send it in the project it is about, and answer with a file name.

## Recorded

Claude Opus 5.6 in a small practice project, from the note it saved:

> **Where it stands**
>
> `basket.py` has a basket total with a percent discount and a bill split, but the split loses cents on uneven bills and its test is skipped. Refunds are half done: `refund()` in `refund.py` ignores discounts, and an uncommitted, unfinished line `def refund_split(` leaves that file unable to import (my reading).
>
> **Do this next**
>
> Ask Kim: "When someone returns an item from a discounted basket, do we refund the full price or the discounted price, and how do we round to whole cents?" The TODO in `refund()` depends on the answer (my reading). Today it returns the full price: an item of 1000 bought at 10% off cost 900 but refunds 1000 (my reading).
>
> **Tried and dropped**
>
> - **Float prices**, to make discounts exact: added in `a21721d`, reversed in `f35ea9d` because the floats drifted.

## What it shows an author

The outline is fixed and the content is free. It tells the agent how to mark what it concluded and did not see, and when to stop and ask. `save` means one new file, where the person says, so it never has to guess a place.
