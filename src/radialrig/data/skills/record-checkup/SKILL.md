---
name: record-checkup
description: Use when the docs check fails records on freshness (C6), when a record's last-verified date nears 90 days, or when the person asks for a checkup on the project's records, a re-check of its rules against the code, or a look for drift.
radialrig:
  id: record-checkup
  version: 1.0.1
---

## First, what binds

- Moving a record's `last-verified` date says someone re-read that
  record today and confirmed it against the project (SPEC-1 section
  8.6). Move it only for a record you re-checked in this pass. A date
  moved any other way is a defect the person can't see.
- A recent date doesn't prove a record was checked. When one record is
  amended, every record that depends on it gets that day's date as a
  propagation mark (SPEC-1 section 8.5). Judge each record in scope on
  its content, not on its date.
- The read changes nothing: no record, no code, no git state. Use only
  commands that read (`git log`, `show`, `diff`, `grep`, `blame`,
  `ls-files`) and the read tools. Don't run the project's tests, scripts,
  builds or package managers during the read; they can write outside the
  project.
- Every change after the read, whether a date moved, a record amended or
  a commit, waits for the person's yes on that item. This is the
  ask-first tier. One yes can cover a set the person names, such as
  "move the dates of every record that holds".
- When a record and the code disagree, either can be the wrong one. Say
  which you think it is and why, and let the person choose. Code changes
  are a separate task: report them, don't make them here.
- Leave `docs/archive/` out of searches. Open an archived file only when
  a record links to it and the claim needs it.

## Which records

By default, every decision and spec whose status is `in-force` or
`draft`, in every folder under `docs/`, subfolders included. Leave out
`docs/archive/` and `docs/templates/`: a template carries
`status: draft`, but it's a blank form, not a record.

Plans are work in progress, not rules. Leave in-force plans out unless
the freshness check fails one or the person names one. For such a plan,
check only whether its work is still under way. Report one whose work
has finished as finished work still pending, and one whose work has
stopped as stopped, for the person to close or restart.

When the person wants a smaller pass, take the records the freshness
check fails now or within 30 days (`radialrig-validate --today <date>`
shows them ahead of time), plus any record they name.

## Re-checking one record

1. Read the whole record. List what it claims that can be checked:
   files, folders, functions, commands, numbers, procedures, behavior,
   text it quotes from other records, its links and its `depends-on`.
2. Start with the sentences that wait on something: "until", "once",
   "not yet", "still", "is the next place", "during" a named phase, or a
   plan named as the one that measures, builds or checks something. For
   each, find out whether the thing has happened. Open the plan it names
   and read its status and closing notes, or search for the event.
3. Check the other claims against the project as it is today. Where the
   record names paths, `git log --since=<last-verified> --stat --
   <paths>` shows what changed since. Where it names none, search for
   the functions, commands or behavior it describes.
4. Check `depends-on`. It lists the records whose change must propagate
   here (SPEC-1 section 3): another record belongs there when a change
   to it would mean rewriting this record's ruling or a condition in
   its consequences. A link given only as background is a mention, not
   a reliance. A record reached through one already listed is covered,
   because the walk follows the chain to its end. Report a reliance
   that's missing, and a listed record the ruling no longer relies on.
   If adding a missing record would make a loop, because that record
   already depends on this one directly or through others, report the
   reliance and don't propose the link. The person chooses.
5. Check that no other in-force record now contradicts it.
6. A claim about the machine or a live service, such as a scheduled
   task, a hosted setting or what a database holds, can't be checked
   from the files. List it under Not checked. It makes the record
   can't tell only when the verdict turns on it.
7. Note when the project already tracks a drift you found, in a plan's
   open items, a parked list or a note beside the data, so the person
   can tell new drift from known drift.
8. Give a verdict:
   - **holds**: every claim you checked is true today.
   - **drifted**: at least one claim is false today, or the project's
     code or practice contradicts the ruling.
   - **can't tell**: a claim that decides the verdict can't be checked
     from here. Say which claim and why.

Which parts count: a false sentence in a decision's Ruling or
Consequences, or a spec's rules, is drift, because those describe the
present and the future. The Why records the reasoning when the ruling
was made, and the History records the past, so an out-of-date fact
there isn't drift unless the ruling still rests on it.

Not drift: wording you would phrase differently, ideas for improvement,
and anything the record itself puts out of scope. Leave those out, or
add at most two as notes.

Name the kind of every drift, because each is fixed differently. A
record can drift in more than one way; name each.

- **finished work still pending**: it describes as future or open
  something that has since happened.
- **behind the code**: the code changed after the record was written,
  and the record should follow it.
- **code falls short**: the rule is still right, and the code or the
  project's practice breaks it.
- **wrong from the start**: the record never matched.
- **undeclared reliance**: `depends-on` misses a record this one relies
  on, or lists one it no longer relies on.
- **contradicted**: another in-force record now says otherwise.

If the pass is more than you can finish with care, stop at a record
boundary, report what you finished, and list the rest as not reached.

## A panel pass

Offer this when the person asks for a panel, or for the most thorough
check, and the harness can start fresh agents on models from two
different vendors.

1. Start one fresh reader per vendor, each over the whole scope. Its
   brief restates "First, what binds", "Which records" and "Re-checking
   one record" in your own words, gives the report shape below, and
   says it changes nothing and starts no agents.
2. When both have reported, give each reader the other's findings that
   it didn't raise itself: the same reader if the harness can resume
   it, otherwise a fresh one on the same model. It checks each one
   against the files and answers confirmed or rejected, with file and
   line either way.
3. Merge. A finding stands when the files confirm it, whoever raised
   it. Where the readers still disagree, give both views and say which
   you think is right and why.
4. Report as below, with each finding marked by who raised it and who
   confirmed it, and the time each reader took.

Where only one vendor's models are available, say so, and offer one
reader or two fresh readers on the same model.

## The report

Give it in chat, counts first, so the person can decide from the top.
The kind counts are findings, so they can add up to more than Drifted.

```
Re-check of <n> records at <short commit>
Holds <n>, Drifted <n>, Can't tell <n>, Not reached <n>
Drift by kind: finished work still pending <n>, behind the code <n>,
code falls short <n>, wrong from the start <n>,
undeclared reliance <n>, contradicted <n>

<ID>: drifted
- <kind>: "<the claim, quoted>" against <what is true, with file:line>.
  Wrong side: record or code, because <reason>.
  Known: <where the project already tracks it>, or new.
  Fix in one sentence: <fix>.

<ID>: can't tell
<the claim, and why it can't be checked here>.

Holds: <IDs>
Not reached: <IDs>
Not checked: <claims about the machine or live services, by ID>
Notes: <at most two>
```

Evidence beats adjectives. Where you didn't check something, say so.

## After the person answers

Ask which side changes for each drifted record. Then, for each item they
approve:

- **A record that holds:** move its date with `amend_ruling` in
  `metadata` mode, which refuses any other change.
- **A record that is wrong:** amend it with `amend_ruling` in `position`
  mode. The tool walks its dependents. Read each one it names before you
  list it as unchanged.
- **An undeclared reliance:** add the missing record to `depends-on`, or
  remove the one no longer relied on, and move the date in the same
  direct edit (SPEC-1 section 8.6). The tool's `metadata` mode carries
  the date alone.
- **Code that is wrong, or code that falls short:** change nothing
  here. List it for the person as work for another task.

Where the tools are absent, edit under SPEC-1 section 8. Then run the
docs check (`check_docs`, or `radialrig-validate`), show the person each
ruling sentence the tools returned and the diff, and commit nothing until
they say yes, unless the project's git rules count the yes they just gave.
