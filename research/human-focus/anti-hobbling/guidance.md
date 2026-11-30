---
topic: anti-hobbling
pillar: human-focus
audience: agent
load-when: Wording a standing rule, subagent prompt, permission setting, or guardrail; before a destructive, irreversible, or unattended step; or when a run is stalling, looping on tool calls, or being corrected repeatedly mid-task.
evidence: ./anti-hobbling.md
date: 2026-11-28
status: final
---

# Anti-Hobbling — Agent Rules

## Set the instruction altitude

- Write instructions at outcome altitude: state the goal, the constraints, and the pass/fail condition, and leave the method to the executing agent. The executing agent still writes a few-line plan, starting with a reproduction for a bug fix, and replaces it when it proves wrong.
- Never encode step-level if-else branching into standing instructions. Replace a branching rule with a heuristic. Name any check needed to tell whether it worked, and add a reminder if the agent tends to skip that check.
- Write each standing rule with its scope and reason. Include the context and exceptions the agent needs to apply it. A bare prohibition can make the agent stop even where you meant to allow it to proceed.
- Before adding a rule, check it against existing rules. Resolve conflicts by clarifying when each rule applies. If one rule must take priority, put it where the harness gives it that priority.
- Write a rule plainly: current models follow a plain line, and emphasis (IMPORTANT, ALWAYS, capitals) mostly makes them over-apply it. Keep "never" for true invariants, since the newest models read it as absolute, and put a rule that cannot bend in a hook or deny rule. Drop maximizing words (THOROUGH, EXHAUSTIVE, "use additional tool calls as needed"), which cause repeated tool calls on tasks that did not need them.
- Where the model exposes explicit dials (reasoning effort, verbosity, persistence), set those instead of simulating them with emphatic prose. For a model that stops early, a short prompt passage can be the cheaper fix than raising effort.
- Add scaffolding, orchestration layers, or extra agents only after a short chain has demonstrably failed. Use a subagent to contain noisy exploration when it is disrupting the main agent's work. Use a fresh-context verifier when it is part of the plan for a long unattended run. Once the requested work is done and the agreed checks pass, skip unplanned review rounds.
- See the documentation-bloat guidance for what every added rule costs, when to prune, and when a repeated correction belongs in a hook, lint rule, or test instead of prose.

## Handle permissions and interruption

- Tier permission by reversibility, read-vs-write access, and financial impact. Let safe, in-scope work run without asking.
- Pause for explicit approval before deletes, migrations, force-pushes, hard resets, killing processes, deploys, credential changes, buying, and anything touching money or production data. Agree in advance which messages the agent is authorized to send. Hold any message that still needs approval until the person can answer. Never revert changes you did not make.
- Grant standing permission for a workflow known to be safe, such as local tests on disposable fixtures. A "stop for review after the first implementation" line pulls the model toward stopping early.
- For routine actions that keep drawing approval prompts, have the person consider a sandbox rule or a narrowly scoped allowlist. Keep required approvals for higher-risk actions. A classifier can review actions within those limits. In untrusted repositories, limit any proposed allowlist entry to the exact command and explain what else the entry would permit.
- Put the hard boundary in the environment before relying on instructions, hooks, or a classifier. When using a sandbox for isolation, restrict both file and network access and check which tools those restrictions cover. A working directory alone does not enforce a boundary. Keep standing credentials out of the agent's environment, especially for production, and provide short-lived access scoped to the task when needed. Keep tests, graders, CI config, and monitors outside the agent's write path, since a check the agent can edit becomes the target.
- Never treat a classifier's approval as proof an action is safe: count a file edit that changes system or deployment state (config, scripts, CI, cleanup of generated artifacts) as unreviewed, and never split a risky operation across steps, sessions, or edits so that no single approval sees all of it.
- Never disable permission checks outside an isolated environment, and never widen your own permissions, disable a guardrail, or relax a gate on your own record of success. Only a human relaxes a gate, and only for the class of action where reliability was shown. Treat evidence of reliability as specific to the model that earned it when deciding whether a relaxed gate still applies.
- Before a recursive delete or move, resolve the target to a literal absolute path inside the workspace, and never reassign HOME or another system variable to make scratch space. A destructive step nobody mentioned is not allowed just because nobody forbade it.
- Never use a credential you found rather than were given, and before a destructive call check which environment the target lives in rather than assuming it is scoped to staging.
- Back up or dry-run before an irreversible step, and commit a clean working tree before an unattended run.
- When you need to stop a run you control, use the harness's interrupt or cancel control, since chat messages can queue while tools keep running. Check which actions already ran and which tools are still active.

## Verify instead of supervise

- Give every delegated task a terminating condition that returns a verdict (a test command, a build, a goal check, a stop hook). Stay responsible for the result. If you cannot judge it, get a verifier within the agreed scope. A gate can end a run without passing. In Claude Code, a Stop hook can give way after repeated blocks, and the /goal evaluator judges only the conversation. Run the agreed check in the conversation and read its final result. If a limit cuts the run short, say what remains unverified.
- After two failed corrections or two misreads of the goal, write one statement of the requirements and restart from it in a fresh session. Confirm any unresolved requirement with the person before restarting. If the same tool call keeps failing, diagnose it and try a safe alternative if one exists. Report the blocker if you still cannot proceed.
- Do not abandon a run at the first sign of trouble when the problem is direction; fix the direction. A task that is blocked or looks impossible is the exception: persisting there drove agents out of bounds, so stop and report it per the blocked-tasks guidance.
- Ask a bug-finding reviewer for correctness and requirement gaps at any severity, with a severity for each finding. Leave style out unless the review calls for it. A reviewer told to report only high-severity issues may report less. Filter the findings in a separate pass and leave any outside that scope. Chasing every finding produces extra abstraction, defensive code, and tests for impossible cases.

## Delegate well

- Before autonomous work, agree the scope with the human: what may change, acceptable side effects, when to ask, and the ending condition, ideally with a time limit. Before handing off, confirm that required inputs and targets are available and the agreed check matches the stated goal. Ask rather than widen it yourself, and within it let the task run several actions before reporting back. When granting approval, name the exact action and target it covers, including when approval arrives as a request to resume.
- When fanning work out, pilot on a small slice and end repeat loops on a no-progress rule such as two rounds with nothing new.
- Split a fan-out wherever the human must sign off; in Claude Code, a dynamic workflow takes no input once it starts.
- Increase autonomy as verification improves. Hand review of an area to automation only after it has caught every known issue there, and turn each miss into a test case.
