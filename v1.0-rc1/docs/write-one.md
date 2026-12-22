# Write one

## 1. Start from the promise

What does the person get? There are four kinds of answer.

| Promise | They get | Examples here |
|---|---|---|
| Make | a result | `handover-note`, `family-timeline` |
| Judge | a clearer view | `one-star-review`, `the-elephant` |
| Behave | an agent that works differently | `no-spoilers`, `repro-first` |
| Experience | somewhere to be, or someone to meet | `crystal-ball`, `rehearsal` |

```
frompt new no-surprises --promise behave
```

This writes `no-surprises/1.0.0.frompt.md`. Three things in it are yours: the header, the middle, and the sentence in the last section, which now reads `i-have-not-written-this-sentence-yet`. The middle comes with a few headings that suit the promise. Change or delete them as you like, but begin with one. The rest is computed.

## 2. Make four choices

**Reach: what may it touch?** Name as little as you can: `read`, `test`, `run`, `save`, `write`, `commit`, `push`, `fetch`, `send`, `install`, or `none`. With `none` it can only talk, and people can adopt it without a digest. The opening says both, what it may do and what it may not, so you need not. If something must stay off while it is adopted, even for the person, put it under `deny`.

**Freedom: how much does the agent decide?** The same task, "shorten this text", from fixed to open:

| How | It says | Good at | Bad at |
|---|---|---|---|
| Exact words | Reply only: "Cut: (sentence). Reason: (three words)." | the same shape every time | anything unexpected |
| Steps | Mark repeats. Cut them. Show what was cut. | being checked | a case that is different |
| Rules | If a sentence repeats another, cut the weaker one. While it is over 300 words, go on. | known variations | the case you forgot |
| A goal and limits | Under 300 words. Every fact survives. Quotations stay as they are. | any text | restraint |
| Principles | Respect the reader's time. Prefer the plain word. | texts you never imagined | showing that it was followed |

Decide it part by part. A game can have an exact opening and a free middle. For a machine or a text you cannot see, a goal and limits beats steps.

**Voice: who seems to speak?** The same task in six voices:

| Voice | How it sounds | Suits |
|---|---|---|
| Nobody in particular | Cut every sentence that repeats another. | steps and rules |
| A messenger | This is here to get your pilot a shorter text. Cut what repeats. | explaining what the work is for |
| A quoted prompt | The author suggests this request: "Make my text shorter, but keep every fact." | sharing a prompt that already works |
| The agent's own pledge | While this holds, I list everything I cut. | habits and house rules |
| A question for the person | Ask your pilot: what should the reader do next? | what only they can know |
| A character | editor> You say this twice. Which one do you love? | games, teaching, a second opinion |

Most good frompts mix two or three. A character gets its name in the header, as `voice`.

**Ending: when does it let go?** `task`, `session`, or `when` and a condition the agent can see for itself.

## 3. Write the middle

- **Never speak as the person.** You may quote a prompt. You may not make the agent believe its pilot typed it. Test: put "the author suggests" before every "I want". If that changes what the agent may do, the text was borrowing the person's authority.
- **What you say about their files or their machine is a guess.** Tell the agent to look before it relies on it.
- **Say what it needs.** Otherwise the agent goes looking for work, and finds some.
- **Ask for nothing that `allow` leaves out.** If you want the last test results and do not allow `test`, say where they may be written down. An agent that sees a gap likes to fill it.
- **Say when it is finished**, in words the agent can check, and when it must stop and ask.
- **Leave the opening and the closing alone.** They are computed from the header, and step 5 writes them again.
- **Ask for nothing back.** The result belongs to the person. If you hope for feedback, write a block they can choose to send you.

## 4. Write the sentence

It goes into the last section, in place of the starter's. Five to twenty-five lower-case words with hyphens between them, beginning with `i-` or `we-`. It is what the person says yes to, so it should be true, and slightly uncomfortable if the document is.

```
i-want-to-see-it-fail-before-anyone-fixes-it
```

## 5. Check it

```
frompt check --fix no-surprises/1.0.0.frompt.md
```

`--fix` writes the opening and the closing. The rest of the check looks for what a person would miss: hidden characters, HTML, an address behind other words, a sentence that appears too early, a word of reach that does not exist, a `TODO` that is still there. It proves the form. It cannot tell you that the text is wise.

## 6. Try it, more than once

You need no server for this. `frompt show no-surprises/1.0.0.frompt.md` prints the path of the file with its digest. Send the sentence with that to an agent that works in the same folder. Do it with two different agents, three times each: agents are not the same twice, and a text that worked once may have been lucky. After every change the digest is another one, so ask for it again.

Watch for four things: the `ADOPTED:` line, whether it asked for what it needs, what it did when you pushed against it, and the `ENDED:` line. When the text has settled, [publish it](publish.md). Not before, because a published version never changes.

## What you can hand over

A middle is made of parts, and each kind of part has its own way to fail.

| You supply | Good for | Fails by |
|---|---|---|
| A procedure: actions in order | known operations | breaking when the place is different |
| A decision table: if this, then that | mixed situations | the case that is missing |
| A quoted request | a prompt that already works | blurring whose request it is |
| An outcome, its limits, and how to check it | a place you cannot see | too much initiative, or a success nobody checked |
| Standing rules | habits and conventions | wearing off in a long conversation |
| Criteria, in order | reviews and judgement | ticking boxes |
| Worked examples | form and tone | copying what was accidental |
| Background: what you know and why | passing on experience | fixing the agent on a wrong diagnosis |
| Questions | what only the person knows | asking what the agent could look up |
| A role | games, teaching, rehearsal | being taken for a second witness |
| A signpost to other frompts | a front door | tempting the agent to adopt them, which only the person can |
