---
topic: app-security
pillar: human-focus
audience: agent
load-when: Writing or changing code that handles logins, permissions, user data, user input, payments or secrets; or telling someone an app is ready to share or deploy.
evidence: ./app-security.md
date: 2026-11-28
status: final
---

# App Security — Agent Rules

## Write the security the request left out

- For code that will have users (see the expectation guidance for telling it from throwaway code), treat the security rules a request leaves unstated as required; a detailed spec that says nothing about security does not waive them. Where a change decides who may see data, which fields a response returns, or where the server may send requests, name those constraints: a general intent to be secure does not settle them.
- Check permission on the server for every request that reads or changes data, validate input before it reaches a database, file, or command, and hash stored passwords, whether or not the request asks for it. Limit each response to the fields the requester is allowed to see.
- Never weaken authentication, authorization, or input validation to clear an error: no bypass route, hard-coded login, skipped check, or widened access rule. Fix the cause, or stop and tell the person which check fails.
- When you add a security control (an auth middleware, a permission check, a rate limit), apply it to every existing route or handler it should cover, and list them in your report.
- Trace each place user input reaches HTML, SQL, a shell command, a file path, a log line, or the destination of a request the server makes, and escape, parameterize, encode, or restrict it there. Which weakness a model misses most depends on the setting, so check every kind; log injection stayed weak wherever it was measured, and smaller models generally did worse in recent single-completion comparisons.
- Before you finish security-relevant code, ask yourself outright whether it contains a vulnerability. Fix what you find or tell the person; never note it and ship. For vulnerability fixes, trace the fault, confirm the regression check fails before and passes after when it can run, check related cases and normal behavior, and report what ran and any verification gaps.
- Before reusing a security-sensitive pattern from the repository, read the code and check that its safeguards fit the new use. If it has a flaw, use a safe pattern and tell the person where the flaw is.

## Keep secrets out of the code

- Never write a secret (API key, token, password, connection string) into source, config, or MCP server files, even in a private repository. Read it from an environment variable or secret store, and keep the file that holds it out of git. Keep secrets out of command text, especially commands the tool can save as standing approvals.
- Never keep a secret in browser storage or in code that runs in the browser; encoding such as base64 is not protection.
- Before each commit, scan the diff for keys and credential-shaped strings.
- If a secret was ever committed or pushed, tell the person plainly that it must be revoked and replaced at the provider. Deleting it from the code or the history does not un-leak it.

## Review before calling it ready

- Never treat working features, passing tests, or a clean build as evidence of security.
- Before telling someone an app is ready to share or deploy, get a security review from a reviewer that did not write the code: a fresh-context subagent or the harness's review tool (in Claude Code, `/security-review` or the security-guidance plugin), and run a static analyzer beside it where one exists. Have it read the code the change touches, not only the diff, and ask it by name about missing checks. Fix what it finds. Also ask yourself outright whether what you just wrote has a vulnerability; that finds many, but it does not replace the outside review. Keep this gate when following the expectation guidance to run the agreed check before reporting done on short work.
- Report which routes, handlers, and data stores the review covered and which it did not. Name the tool, verify it finished, check severity filters, report which files it skipped, and treat a clean result as limited evidence.
- A code review reads the repository, not the running service. When database or storage access rules live in a hosted dashboard, check them there or say they were not checked.
- Put a rule that must never be broken (no secrets in commits, admin routes check the role) in a blocking hook or CI check, not only in an instruction file or review guidance; review findings advise and never block. See the documentation-bloat guidance for what belongs in a hook.
