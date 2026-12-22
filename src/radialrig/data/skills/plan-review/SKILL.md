---
name: plan-review
description: Use when reviewing a plan, code change, record or phase result against its requirement, briefing an agent to review, or starting a second round. Keeps to the scope, fixes only what would make the result wrong, files leftovers in backlog/.
radialrig:
  id: plan-review
  version: 3.4.0
---

## First, the rules that bind

- Where the project has its own rule for how reviews are scoped, where
  leftovers go or how long a review's files stay, follow that rule where it
  differs from this skill.
- State the scope before reading: the work under review, and the requirement
  it is read against (a plan's prescriptions and done-condition, the request
  or issue that asked for the work, a rule or decision in force, the person's
  own decisions). Review the work against that requirement and check that it
  is complete. Anything noticed outside the scope gets a line or two in a
  separate list, where it is and what it seems to be; it is not investigated,
  tested, rated, or given a suggested fix. A review asked to look for
  problems keeps finding more, and the work grows with every round.
- A brief that hands the review to another agent says the same: it names the
  scope and the requirement, asks for the work to be reviewed against it and
  checked for completeness, asks for the separate outside list, and never
  asks the agent to look for problems.
- Only a finding that would make the result wrong gets fixed. The rest are
  recorded, and only a change worth making later is filed.
- The review changes nothing while it runs. Fixes come after the findings are
  sorted, between rounds.
- Settled decisions are out of scope absent evidence the decision did not
  have. Decline by citing the decision ID, and route a genuine reopen as a
  new decision rather than as a fix.
- A failed review does not become a pass. The person's override of a failed
  review is recorded as waived, not passed; the review's stated criteria are
  never amended to admit what failed them.
- Two rounds for the whole change, then stop. Reads of its parts, of the
  joined result, of the fixes and of the pull request all count; a plan's own
  review is counted separately. If something still seems to need review after
  the second, say so to the person instead of starting a third.
- A review's files are working notes. Once its last round has closed and its
  findings are worked, they leave the project and a few lines of record stay.
  Kept, they drift from the code they describe, and an agent that searches
  into them meets closed findings.

## When it fires

Someone asks for a review or a check of work against what it was meant to do:
a plan, design doc or spec, a code change or commit, a record, or a phase's
result. It also fires when you brief another agent to review, when a review
enters a second round, and when a finding re-argues something already
decided. It governs how the review runs and what happens to its findings, not
the content of the work.

## What this produces

A findings list with the scope stated at the top. Every finding inside the
scope carries its severity and its mark against the fix test below. The list
of what lies outside the scope sits apart, present even when empty. Each
finding takes a line or two: the defect, where it shows, and what settles it.

## Which findings get fixed

Report every finding inside the scope, each with its severity: a reviewer told
to report only the serious ones reports less. Then mark the ones that would
make the result wrong: the work fails its requirement or done-condition,
contradicts a rule or decision in force, breaks something that worked, or
leaves a check unable to tell pass from fail. A case normal use won't reach is
listed, not fixed, unless it risks data, money or a secret. The marked findings
are fixed between rounds. Nothing else is fixed in this review, and nothing
outside the scope is fixed without the person's yes.

## Where the leftovers go

Sort the unfixed findings and the outside list once, yourself, without asking
the person where each one goes:

- A change worth making later goes into `backlog/` at the project's root,
  one file per item, named `YYYY-MM-DD-short-name.md`. The file says what the change is, where
  it sits, and who found it. Make the folder when the first item needs it.
- Everything else stays in the review's record, one line each, and is not
  filed: nits, wording slips, notes on test coverage, and rare cases not
  worth a change.

Nothing in `backlog/` is a rule or a decision, and RadialRig does not check
it. A filed item waits for the person; filing it is not a reason to fix it.

## When the findings are worked

The review's record is a few lines: what it found, what was fixed, and what
was left and why. It goes in the plan's execution log, or in the commit or
pull request description when there is no plan. Briefs, readers' reports,
finding lists, probes and screenshots are working notes, wherever they sit.

The notes leave after the last round has closed and its fixes are in, not
sooner: a second round needs the findings and the probes to check the fixes.
Then:

1. Check that every finding is fixed in the work, filed in `backlog/`, or
   named in the record as left.
2. Move a tool or a test file that something still uses to where the project
   keeps such things, and point what uses it there.
3. Zip the notes outside the project and check the zip against them, unless
   git already holds them and the person is content with that. Where the
   project has no rule for where the zip goes, ask the person, and name the
   place in the record.
4. Delete them from the project, and repoint or remove any link to them.

Ask the person before clearing out notes an earlier review left. That is the
ask-first tier.

## When the work is a plan

A plan review grades whether the document states what a plan has to state,
which is a separate job from grading what it says. Name the absence. Do not
compensate for it: supplying the missing structure yourself and grading
against it keeps the gap out of the findings. Each of these three absences is
a finding in its own right, filed whether or not the content is good.

1. **No stated outcome.** The plan never says what hurts, for whom, and what
   observable result means it worked. A plan whose completion boundary is an
   inventory of artifacts and process events has no outcome - say so. Nothing
   can be steered to an unstated target, and no amount of process discipline
   substitutes for one.
2. **Ungraded claims.** Load-bearing statements are not marked decided (who,
   when, ID), verified (checked against what), or assumed (why that is safe
   enough). Finding individual undefined terms is not this finding; the
   absence of the grading itself is. A disputed assumption gets the smallest
   probe that settles it, never an architecture. Also hold each prescription
   against the decision it rests on: a "never", "only" or "must" that the
   person's quoted words don't contain, which the plan neither lists as
   assumed nor puts to the person as a call, is filed as ungraded. Text
   copied in from a working note counts the same. The fix is one line under
   Assumed, or a call with a recommendation, never a rewrite.
3. **No pinned invariant set.** Nothing states what must be re-proved on
   every revision regardless of how narrow the round is. Without it, a
   corrections-only pass scores clean and the next full review fails on what
   the correction broke. Ask what round two must re-prove beyond the deltas,
   and pin the answer in the findings.

If the plan supplies one of these, say so and move on. The finding is the
absence, not the quality.

## When the review runs a second round

- **Freeze, then batch fixes.** Pin the version under review; fixes land after
  the round closes. Never edit under review.
- **Round two checks the fixes.** It asks whether each fix from round one
  closes its finding, the probe or test that failed before the fix passing
  after it, and for a plan it re-proves the pinned invariant set. It does not
  look for new problems.

## Done when

The scope is stated at the top of the findings; every finding inside the scope
carries its severity and its mark against the fix test; the outside list is
present, even when empty; only the marked findings were fixed; each leftover
worth doing is a file in `backlog/` and every other one is a line in the
review's record; the record is in the plan's log or the change's description
and says where any zip went; the working notes have left the project; for a
plan, each of the three absences is filed or noted as supplied; a second round
names the fixes it checked; and no third round ran without the person's yes.
