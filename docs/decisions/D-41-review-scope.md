---
id: D-41
title: How reviews are scoped, and when reports leave the repository
type: decision
status: in-force
grade: decided
owner: thejug923
scope: RadialRig
effective: 2026-12-22
last-verified: 2026-12-22
supersedes: none
replaced-by: none
depends-on: SPEC-4
---

**Status: in-force.**

## Question

What may an agent asked to review work look at, what happens to what it
finds, how many rounds does a review run, and how long do a review's files
and other reports stay in the repository?

## Ruling

1. **A review brief names its scope.** Every brief that asks an agent to
   review or check work names what the agent reads and the requirement it
   reads it against: a plan's prescription, a phase's brief, an issue, or
   the owner's decisions. That holds for a code review, a review of a plan
   or of records, a security review, a release review, and any agent asked
   to check work. The brief asks the agent to review the work that was
   done against that requirement and to check that it is complete. It
   never asks the agent to look for problems, or to look beyond the scope.
2. **Inside the scope, the reviewer reports every finding**, each with its
   severity.
3. **Outside the scope, the reviewer only lists.** It keeps a separate
   list, a line or two for each item it noticed: where it is and what it
   seems to be. It does not investigate, test, rate or suggest a fix for
   anything outside its scope.
4. **Only what would make the result wrong is fixed, and the agent sorts
   the rest.** Of the findings inside the scope, the work fixes the ones
   that would make its result wrong or break a hard requirement. A case
   normal use won't reach is listed, not fixed, unless it risks data,
   money or a secret. The agent running the review sorts what is left
   itself, both the unfixed findings and the items listed from outside the
   scope. Anything worth doing later goes in the project's backlog, which
   here is an issue or a note in `bug/`. The rest is one line each in the
   review's record. Nothing outside the scope is fixed without the owner's
   yes.
5. **A confirm round checks the fixes only.** A round after the first asks
   only whether each known finding's fix works, its probe or test failing
   before the fix and passing after. It does not look for new problems.
6. **Two rounds for the whole change, then stop.** Reads of the change's
   parts, of the joined result, of the fixes and of the pull request all
   count toward the two. A plan's own review is counted separately. If
   something after the second still seems to need review, the agent says
   so to the owner instead of starting a third.
7. **A finished report leaves the repository.** `reports/` holds only what
   open work still uses. A review's files leave in the commit that carries
   its fixes. Any other report, such as a proof, a study or an audit,
   leaves once what it says is in the code, a governed record or a plan's
   log. Before either leaves:
   - its record goes into the plan's execution log, or into the pull
     request's description when there is no plan: a few lines on what it
     found, what was fixed and what was left;
   - a finding left unfixed that is worth doing later is in an issue or a
     note in `bug/`, as rule 4 says;
   - a tool, a test file or a reference that something still uses moves to
     where that thing is kept;
   - the files go into a zip outside the repository, checked against them,
     so what happened can still be looked up.

   Two things stay until they are done with: a file an in-force plan sends
   its reader to, until that plan closes, and the newest release's record,
   until the next release's replaces it.

## Why

The review of issue #72 showed what an open brief costs. The brief listed
what to look for, and round one returned six major findings and two minor
ones from two readers. All were fixed. Two would have made the result
wrong; most of the rest were cases an ordinary project would not meet,
and the code roughly doubled. Rules 1 to 4 bound that: a limited scope, a
brief that asks for completeness and not for problems, and a list for
whatever lies outside. A case normal use won't reach can still count as a
wrong result, so rule 4 names it and says when it is worth a fix.

The confirm rounds of the 0.1.20 release review kept returning ever-rarer
filesystem cases, so rule 5 holds a confirm round to the fixes for the
known findings. Rule 6 is this project's judgment that after a second
round, reviewers re-argue settled points rather than find real defects. It
counts the whole change because a limit on each review starts again with
every read. A change read in parts, then joined, then as a pull request
could pass two rounds without breaking such a limit.

Rule 2 keeps asking for every finding inside the scope, with its severity,
and rule 4 sorts them in a separate pass, because a reviewer told to report
only the serious ones may report less (the research guidance on
anti-hobbling). The limit is on where a reviewer looks, not on how much it
reports there. The agent does that sorting because a list of small
leftovers costs the owner time and seldom needs their judgment.

When rule 7 was made, `reports/` held 751 files and 51,496 of the
repository's 76,474 lines of Markdown, nearly all of it about finished
work. A search for `plan-review` outside the archive returned 359 lines,
288 of them from `reports/`. Old report text drifts from the governed
documents and from the code. So rule 7 lets a report go once its
information is in a fix and the code holds it, and keeps it reachable
outside the repository for an agent that has to look back. The research
guidance carries the reason: context-rot asks for "a small set of
high-signal tokens that gets the outcome", since "adding context has a
cost", and documentation-bloat warns that "agents follow stale lines". A
worked finding describes a fault the code no longer has, so an agent
whose search lands on it reads a closed fault as an open one.

Admission under [D-10](D-10-governed-scope.md): without this record,
reviews here return to open-ended problem hunting, and finished reports
pile up beside the records again.

## Consequences

- Each review brief gains a scope section and asks for an "outside the
  scope" list in its output.
- The agent running the review sorts the in-scope findings by rule 4
  before anything is fixed, and the review's record says which were fixed,
  which went to an issue or `bug/`, and which were left.
- [SPEC-4](../spec-git-environment.md) section 3 says when the pull request
  into `master` gets a fresh reader and when that read is skipped. A read
  it calls for is one of the two rounds. When both are already used, the
  agent tells the owner, as rule 6 says, and does not drop the read on its
  own.
- A security review's scope is security, so its findings there are inside
  its scope.
- This record does not say who reviews; the owner chooses the readers for
  each review.
- The issue #72 review ran before this record, and its record shows every
  finding fixed.
- The first clear-out zipped everything under `reports/` as it stood at
  commit `ce9deb7`. `reports/README.md` says where the zip is, how to read
  one file from it or from git, what stayed, and until when.
- A path under `reports/` written in a record, a closed plan, a bug note
  or a comment stays as written after the file leaves, because it says
  where the file was. A Markdown link to one is repointed or taken out in
  the same commit.
- The shipped plan-review skill carries these rules, in its own words, to
  the projects it ships to. This record governs the reviews run in this
  repository.
