---
topic: documentation-bloat
pillar: agent-focus
audience: agent
load-when: Choosing what an always-loaded instruction file (CLAUDE.md, AGENTS.md, MEMORY.md, rules, skill bodies) holds, reviewing or pruning one, or deciding where a new standing instruction belongs.
evidence: ./documentation-bloat.md
date: 2026-11-28
status: final
---

# Documentation Bloat — Agent Rules

## Decide what earns a place in an always-loaded file

- Include only what the agent would otherwise get wrong: commands it cannot guess, non-default style, testing steps, repo etiquette, project-specific decisions, environment quirks, and gotchas the code does not show.
- Exclude what the code shows: repository overviews, standard conventions, file-by-file descriptions, API docs (link instead), fast-changing facts, and tutorials.
- Do not bulk-expand an instruction file. Avoid generating a file that repeats existing documentation. A short generated draft may help where the repository has no other documentation.
- Apply the per-line test: if removing a line would not cause a mistake, delete it.
- Where agents write most of the code and no rules file is committed, propose a short one to save wasted steps. Keep it current because agents follow stale lines.
- When a standards file conflicts with current code or dependencies, check which reflects the current requirement. Flag any instruction you can confirm is stale. When authorized to edit the file, replace a stale instruction with the current procedure if agents still need the guidance.

## Budget the always-loaded total

- Budget all always-loaded files together, imports included. Claude Code's docs suggest about 200 lines per file. Use that as a guideline against bloat, not a count to hit, and cut for relevance. In Claude Code, @imports load at launch, while path-scoped rules, skill bodies and nested CLAUDE.md files below the starting directory load only when needed. Skill descriptions load at startup. In Codex, AGENTS.md files past a combined size cap (32 KiB by default) are not loaded.
- In Claude Code, only the first 200 lines or 25KB of MEMORY.md load. Near the cap, compress to one line per entry and move detail to topic files. Drop a stale entry as soon as its reason no longer holds.
- Measure skill budgets — about a hundred tokens per description, a few thousand per SKILL.md body — with the current model's tokenizer, since a new tokenizer can make more tokens from the same text.
- Keep references one level deep, and give a reference file over 100 lines a table of contents.

## Route each rule where it can work

- Route multi-step procedures and anything scoped to part of the codebase into a skill or path-scoped rule; a script costs only its output.
- In Claude Code, put a rule that must survive compaction in the root CLAUDE.md, an unscoped rule, or a SessionStart hook with the `compact` matcher, never in a path-scoped rule or a nested CLAUDE.md, and put a skill's key instructions at the top, since bodies come back truncated from the end; the context-rot guidance lists what compaction re-injects.
- Write documentation pointers as conditions ("read db.md for schema changes"), not as reads required before every edit.
- Keep skills compact and use only those the task needs. Specify the steps that matter and leave the method open where the agent can choose it. Avoid drafting a skill from scratch before attempting a one-off task. When maintaining the skill list, remove unused skills and combine look-alikes that cover the same tasks.
- Load a third-party skill only if it matches the project's library versions. Before adopting one for routine use, compare its results with and without the skill on representative tasks.
- Write a skill description as its trigger condition, key words first, since harnesses truncate it, and put gotchas first in the body.
- Put a check that must run every time in a hook, and turn a correction needed three times into a hook, lint rule, or test. A hook that runs after an action cannot stop its side effect.
- Written rules can help an agent follow a limit. Repeat a hard limit when briefing a step that could cross it.
- Share one file across toolchains through @import or native loading, not a prose "read AGENTS.md" line, and not a symlink where anyone works on Windows. In Claude Code, any project CLAUDE.md or CLAUDE.local.md stops AGENTS.md loading by default.

## Prune and maintain

- Prune by ablation: remove one group of instructions, examples, or tools at a time, re-run representative tasks, and keep each cut that holds. Start with requirements that add steps to routine work, such as comparing several approaches when one would suffice. After a model change, retest standing guidance and effort settings on the models that use them, then prune outdated cautions from instructions and memory. State each instruction once.
- Before adding an instruction, run the task without it to confirm the gap, then write the minimal instruction that passes several scenarios.
- In Claude Code, use `/context all` to see which instruction files loaded at launch, `/skill-doctor` to see which skills go unused, and `/doctor prompt-audit` to check for outdated or conflicting instructions. In Codex, ask the agent to restate its instructions.
- Edit the lines or sections the request calls for. Show the human the diff. Add no directive the user did not ask for.

## Write each rule so it can be checked

- Make every rule concrete and checkable ("Use 2-space indentation," not "format code nicely"); cut redundancy, not the concrete detail the agent needs.
- Write a review rule as an invariant plus the safe alternative, scoped to its directory, and test it on a violating, a safe, and an unrelated change.
- Avoid blanket word or length caps on agent responses. Set a hard limit when the task or output format requires one.
- When a skill or rule makes you pause, refuse, or change course, name the file and quote the line.
- See the anti-hobbling guidance for altitude, each rule's scope and reason, emphasis, rule conflicts, and where hard limits belong.
