---
id: D-36
title: The skills kit and its install form
type: decision
status: in-force
grade: decided
owner: thejug923
scope: RadialRig
effective: 2026-12-21
last-verified: 2026-12-21
supersedes: none
replaced-by: none
depends-on: D-34, D-35
---

**Status: in-force.**

## Question

RadialRig ships a docs kit through two install surfaces — the CLI and
the guided local page ([D-34](D-34-harness-agnostic-package.md)). A
second kit joins it: agent skills, installed and removed on the user's
request at project scope. In what form does the skills kit
ship, what CLI surface does it get, and where does an installed skill
land?

## Ruling

1. **The skills kit ships in the same package and through the same
   install surfaces** as the docs kit. The CLI and the guided page
   drive the same engine functions, and where both offer a capability
   they behave alike (D-34 rule 3).
2. **The CLI surface is a new subcommand family:**
   `radialrig skill add <name>`, `radialrig skill remove <name>`,
   `radialrig skill list`. The docs kit's verbs and the skills kit's
   verbs stay independent, with one crossing:
   `radialrig upgrade` on a mounted project also brings
   up to the packaged version every skill that, for each agent, the
   project already has with all its files in place and none edited.
   It never adds a skill, never puts back one whose files were
   removed, and never writes a file the person edited.
3. **An installed skill lands where its agent reads it, and each skills
   folder is its own path.** The target is data behind a harness-to-path
   map with one row per skills folder — Claude Code at
   `.claude/skills/<name>/`, and Codex and Antigravity, which read the
   same folder, at `.agents/skills/<name>/` — and each row carries the
   plain label the surfaces show; the engine itself stays
   harness-agnostic (D-34 rule 2 applies unchanged). The guided page and
   the app offer the skills as one list per row, and a press there acts
   on the row its list names, for one skill or for every skill; the
   command line acts on every row unless `--harness` names one. A skill
   installed for one row and not another is a state a person chose, not
   a fault, and no surface reports it as one.
4. **Installed skills are tracked with content hashes.** A skill the
   user edited is never silently overwritten or removed — the docs
   kit's edit-detection ethic applies to the skills kit unchanged.
5. **The first skill is session-handoff,** rewritten from its external
   source to conform to the research corpus before it ships.

## Why

The kit goes into the established install surface rather than a separate
distribution: one package, one mount ethic, one review surface. The
subcommand family was chosen over flags on `mount`/`unmount` so the two
kits' lifecycles stay independent, and over a general `kit` verb so no
migration of the docs kit is implied. `.claude/skills/` was chosen over
a neutral directory because a skill that no harness reads serves nobody;
the harness-to-path map keeps the neutrality where it belongs, in the
engine.

Rule 3 gives each skills folder a list of its own because a skill
installed for one agent only is a choice. One list per row puts that
choice in the page's structure instead of in a sentence, with as little
reading as possible.

The two surfaces owe each other parity where a capability exists on
both, and the command line may offer options the page cannot (D-34
rule 3).

An upgrade that left the project's skills behind was reported as a fault
(BUG-0020), so rule 2 has it carry them. A skill the project already
has is a choice the person made, so bringing it to the packaged version
keeps that choice; adding one, or putting back one they removed, would
make a choice for them.

Antigravity reads project skills from `.agents/skills/`, the folder Codex
reads, so the two share one row, labeled "Codex and Antigravity", rather
than two rows writing the same files
(PLAN-0034).

## Consequences

- The strategy record (D-35) names the
  skills kit in its section 3.
- The execution plan for the build,
  PLAN-0006, landed in
  `docs/plans/` before the implementation merged and met every done-condition
  on 2026-08-18.
- PLAN-0015 builds the
  one-list-per-agent form of rule 3.
- PLAN-0021 phase 1
  builds the 2026-10-02 form of rule 2.
