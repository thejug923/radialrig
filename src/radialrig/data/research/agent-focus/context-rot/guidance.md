---
topic: context-rot
pillar: agent-focus
audience: agent
load-when: Work will run long or wide — many tool calls, large file or log reads, deep exploration, or an approaching compaction boundary.
evidence: ./context-rot.md
date: 2026-11-28
status: final
---

# Context Rot — Agent Rules

## Budget the context

- Treat the rated context window as a ceiling for what fits, not a promise of what works: accuracy still erodes with length, though less on some newer models. Don't hold work to a fixed small size; curate what goes in, and clear between unrelated tasks. In a long-running session, finish a coherent slice before switching to unrelated work. Follow the project's handoff and merge steps.
- Curate a small set of high-signal tokens that gets the outcome; adding context has a cost, so add what the task will use, not everything that might help.
- Judge progress by what is verified, not by how much has been read or how many steps have run.
- Retrieve just-in-time: carry identifiers, paths, and queries, fetch content at the moment it is used, and read the slice of a file that answers the question rather than the whole file.
- Use summaries for noisy checks and tests. Open the full log when you need to diagnose or verify something.
- Keep the tool set loaded into context small and relevant to the current step. Load additional tool definitions on demand when the harness supports it.
- Consider delegating noisy side work, such as wide searches or log review, when the raw output would swamp the main transcript and a short summary would suffice. Weigh the extra tokens and use the memory-management guidance to decide what the delegation prompt must restate.
- When the harness compacts or saves state for you, do not narrow scope, stop early, or propose a new session because of how much context window remains; a task budget someone set is different and is there to plan against. Save progress to files and keep working until the task is complete or a real blocker appears.
- When a wrong fact or stale assumption enters context, correct it explicitly and say it is superseded; working around it silently lets it propagate through every later turn. Re-read the changed code and affected callers when the next step depends on what an earlier read showed.

## Compact deliberately

- If manual compaction is needed, wait for a natural pause such as the end of a subtask. Compaction can lose detail. At a planning handoff, consider starting fresh from progress files, tests, and git history.
- Preserve across a compaction: architectural decisions, unresolved bugs, verified state, next steps, and implementation details still in play. Discard tool output that a later edit has made stale, superseded drafts, and resolved detours; don't discard tool output only because it is old.
- Treat a compaction summary as lossy and sometimes wrong: it drops things, blurs recent updates, and can state things nothing supports. Check a summary's claim against files, tests or the saved history before acting on it. Where the harness keeps earlier messages and tool results searchable, retrieve the exact requirement, error text, or test output before acting on a note's paraphrase of it.
- Keep standing rules in files and re-read verbatim any the harness hasn't reloaded after compaction. A summary can drop rules about how to work and what to avoid. Follow the original wording.
- When the person states a standing constraint in chat, write it to the project's durable notes at once. Searchable history can help recover a constraint that a summary dropped.
- In Claude Code, compaction reloads the project-root CLAUDE.md, unscoped rules, auto memory, and the plan from plan mode. Invoked skill bodies may come back shortened or missing. Re-read any skill text, path-scoped rules, or nested CLAUDE.md files the next step depends on that haven't reloaded. If the next step depends on earlier hook output, look for a saved copy. The documentation-bloat guidance says where a constraint that must survive belongs.
- After compaction, verify state against ground truth — files, tests, git status — before acting on what the summary claims.

## Detect degradation in yourself

- Before ending a turn, check the task checklist. If items remain and nothing blocks them, take the next step with a tool call instead of announcing it, and do not report the task complete while an item or a background job is still open.
- Search again only while the core question is unanswered or a required fact is missing. Stop when searches stop yielding new evidence.
- If straightforward work is unexpectedly refused or ends early, check whether a set task budget is too small and flag it if it is. If the response was cut off, check the output limit. If a long session shows signs of context trouble, save progress and consider starting fresh.
- When a session turns forgetful or repetitive without a clear cause, check for a recent model, harness, or configuration change and restart before stacking corrections.
- Before acting on a long context, restate the exact facts you will rely on — file path, line, value — in a short note and work from that note; length hurts even when every fact is retrievable.
- When a long session gives inconsistent answers about earlier decisions, re-ground from durable files instead of trusting recall.

## Hand off clean

- See the memory-management guidance for how to open and close a session, what the durable record must contain, and how to keep it trustworthy.
