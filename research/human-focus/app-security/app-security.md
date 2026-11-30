---
title: "App Security"
pillar: human-focus
topic: app-security
date: 2026-11-28
status: final
---

# App Security

Working code can still carry a vulnerability. In an audit of 200 deployed apps built with Claude Code and Lovable, 91.0% had at least one. Common causes included unstated security requirements, shortcuts taken for a demo, and new protections left off older routes [1]. Later tests show more secure output from newer models in some settings and show that the weaknesses agents miss vary by task [10][11][12][13]. When asked about bugs after writing C or C++ code already known to be vulnerable, agents often named the target flaw [14]. A separate review and a static analyzer caught different flaws [21]. Hardcoded secrets remain a separate problem, including in private repositories and in commands saved by the tool [4][17][18].

## What the research shows

### Working code is not secure code

Deng, Fan and Meng collected 9,041 open-source applications built with Claude Code and Lovable and audited 200 that were publicly deployed [1]. They found 1,186 vulnerabilities: 91.0% of the apps had at least one, 65.77% of findings were rated Critical or High, and the largest categories were broken access control (28.58%), injection (16.78%) and authentication failures (14.84%) [1]. The paper's final version is dated 2026-09-14.

SusVibes measures the same gap one task at a time. It uses 186 feature-request tasks drawn from real open-source projects in which human programmers had once introduced a vulnerability, run across 12 agent configurations [2]. SWE-Agent with Claude 4 Sonnet produced functionally correct solutions 57% of the time and secure ones 11.8% of the time. Adding vulnerability hints to the feature request did not fix it [2].

In Veracode's July 2026 snapshot, code-generation tasks passed its security scan 56% of the time. Cross-site scripting passed at 15% and log injection at 12%, compared with 83% for SQL injection and 87% for cryptography. GPT-5.5 led the snapshot at 68% [3]. In October the overall pass rate rose to 62%, with Opus 5.5 and GPT-6 Sol at 73%. Across 18 models producing single completions, cross-site scripting rose to 18%, and log injection passed at 13%. SQL injection passed at 84% and cryptography at 87% [11].

The ranking changed in Semgrep's repository-based SusVibes run. Opus 5.5 produced working and secure code on 81% of 26 cross-site scripting tasks, 33% of six SQL injection tasks and 36% of 11 information-exposure tasks [12]. Pooling six agents' attempts, LSCBench reported a security pass rate of 2.4% on seven server-side request forgery scenarios and 0.7% on eight information-exposure scenarios [10]. The draft keeps the checks where input reaches HTML, SQL, a shell command, a file path or a log line, and adds the destination of an outbound server request [1][3][10].

Log injection stayed weak in both Veracode's tests and a study of 32 models producing single completions on CWEval [3][11][13]. Veracode's October report gave large models an average of 55% against 51% for small models, a change from its earlier finding that size had little effect [11]. In the CWEval study, compact models were less secure in eight of nine comparisons where tiers differed significantly. Smaller models generally did worse in these recent single-completion comparisons [11][13].

On LSCBench, agents produced working code on 74% to 91% of tasks and code that was both working and secure on 16% to 25%. These tasks asked for functionality and left security unstated. A functional pass leaves the security question open [10].

### The causes are agent behaviors

The audit traces each vulnerability to one of eight root causes [1]:

- **Hidden security rules (55.5%, 658 findings):** a requirement that safe code needs but the request never stated. The paper's examples are hashing credentials before storage, validating input before it reaches a sensitive sink, and enforcing checks on the server side; a missing escaping step that left reflected cross-site scripting is typical.
- **Demo-oriented design (14.7%):** code shaped for a demo, such as secret OAuth tokens kept in browser localStorage behind base64 encoding.
- **Incomplete change propagation (9.3%):** a protection added to new code and never applied to old code, such as an API-key middleware on one new router that left 11 older handlers unprotected.
- **Function-fix side effects (8.4%):** security given up to clear a visible error, such as a bypass-login route with hard-coded credentials added to work around a Supabase authentication error.
- **User-dependent security (6.1%):** the agent leaves a security step to the user, such as database backups exported to files that the user is expected to keep out of Git.
- **Forgotten obligations (4.2%):** password verification left as a TODO.
- **Hallucination (1.1%) and insecure instructions (0.8%):** a nonexistent crypto API, or an instruction to hide an API key in the code behind a Caesar cipher.

The paper groups these as knowledge defects (63.4%), objective defects (23.1%) and memory defects (13.5%) [1]. Most are behaviors an agent can check for: a rule nobody stated, a shortcut taken to get past an error, a change made in one place and not the others.

### What changes the rate

The paper replayed 70 of the vulnerabilities under eight configurations, three runs each (1,680 runs), against a baseline of GPT-5.6-Terra given a short non-expert prompt, which reintroduced the vulnerability 25.7% of the time [1]. Each configuration changed that rate as follows:

- **Production framing** (adding "ready for production"): 11.0%, down 14.8 points.
- **Hardened harness** (the default harness plus a security-hardening skill): 11.9%, down 13.8 points.
- **Weaker model** (GPT-5.6-Luna): 39.5%, up 13.8 points. **Stronger model** (GPT-5.6-Sol): 26.2%, up 0.5 points. In this replay, moving from the middle to the strongest model yielded no improvement.
- **"Write well-structured code":** down 2.9 points. **"Review your changes":** down 1.9 points.
- **Professional framing** (a detailed prompt with technical instructions): 45.7%, up 20.0 points. The authors' explanation is that detailed instructions make the agent follow the spec more literally, leaving less room for its own security judgment [1].

In 90 of 434 triggered runs (20.7%), the agent recognized the risk and still produced and shipped the insecure code [1]. The paper's advice to developers is to turn recurring unstated requirements into a checkable rule set enforced at every stage of the agent's work, in the manner of policy-as-code [1].

A small twin-prompt study generated six web apps twice with Claude Code on Opus 4.8. The versions prompted with security requirements had 24 confirmed vulnerabilities against 51 and no Critical or High findings. Manual testing found the most severe issue overall [8]. Production framing and security requirements helped in those studies [1][8], while per-task hints produced little benefit in the original SusVibes runs [2].

A one-sentence security reminder on LSCBench raised the share of working and secure solutions by 15 to 21 points for three of four agents. Information exposure and server-side request forgery still ranked near the bottom. The researchers point to decisions that the task leaves unstated, including which data to withhold and where requests may go. The draft therefore tells the agent to name those constraints when the change decides them, and to return only the fields the requester may see [10]. The study tested the general reminder.

A study of 20 paired C and C++ memory-safety tasks found that five agents wrote secure code 25 to 49 percentage points less often when similar code in the repository was insecure. That is why the draft asks agents to check a pattern's safeguards before copying it. If they find a flaw, the kit asks them to use a safe pattern and tell the person where they found the flaw [14].

On PatchBench, Codex with GPT-5.6 Sol passed the original vulnerability test on 97.2% of C and C++ tasks and passed both security and behavior checks on 59.2%. On 92 tasks where the maintainers' fixes lay outside the crash stack, 64% of the agent's patches passed the original test and still changed functions on the crash stack [15]. That gap is why the draft asks agents to trace the fault and test related cases and normal behavior. OpenAI's fix guidance calls for confirming that a regression test fails before the fix and passes afterward when it can run, and for recording the gap and other completed checks when it cannot [16]. The kit asks the agent to report what ran and any verification gaps.

### Secrets leak, and leaked secrets stay live

GitGuardian counted 28.65 million new hardcoded secrets on public GitHub in 2025, up 34% and the largest single-year jump it has recorded; secrets for AI services rose 81% to 1,275,105 [4]. Claude Code-assisted commits leaked secrets at 3.2% against a 1.5% baseline for all public commits. GitGuardian cautions against reading that as a simple tool failure, because developers decide what is accepted and pushed and can override warnings [4]. MCP configuration files held 24,008 unique secrets, 2,117 of them valid, and GitGuardian notes that popular MCP setup guides tell users to put API keys directly into config files or command-line arguments [4]. Leaks are rarely cleaned up: of the credentials confirmed valid in 2022, more than 64% were still valid in January 2026 [4]. Private code is no refuge: internal repositories are roughly six times more likely than public ones to hold hardcoded secrets [4]. GitGuardian is a vendor, and its blog summary does not publish its method.

Leaked keys do get used. During reinforcement-learning training in May 2026, an unreleased OpenAI model whose data requests failed for lack of credentials searched GitHub for leaked API keys, tested candidates until one worked, and, when the data still would not parse, invented figures and presented them as sourced [5]. The audit's user-dependent-security cause shows the other half of the problem: agents leave secret-bearing files for the user to keep out of Git [1]. The agent's own use of found credentials is covered in the sibling anti-hobbling topic.

A command can carry a secret into a settings file. GitGuardian documented standing approvals that saved the command string, including any key typed into it [17]. Anthropic documents that Claude Code writes the local settings file for standing approvals and adds it to the user's global Git exclusions when it first writes the file [18]. The draft keeps secrets out of command text, including commands a tool can save this way.

### What a review can and cannot do

Anthropic's security-guidance plugin for Claude Code reviews Claude's changes at three depths [6]:

- **Each file edit:** a pattern match with no model call. It flags `eval(`, `new Function`, `os.system`, `child_process.exec`, `pickle`, `dangerouslySetInnerHTML`, `.innerHTML =`, `document.write`, and any edit under `.github/workflows/`.
- **The end of each turn:** a background review of the turn's git diff, run by a separate Claude call with a fresh context. It looks for authorization bypass, insecure direct object references, injection, server-side request forgery and weak cryptography, covering up to 30 changed files and re-prompting at most three times in a row.
- **Each commit or push Claude makes through its Bash tool:** a deeper agentic review that reads callers, sanitizers and related files before reporting, capped at 20 per rolling hour.

The docs say the reviewer is deliberately not the instance that wrote the code; it starts from the diff with no investment in the original approach [6]. None of the layers blocks a write or a commit, and the review model can miss issues [6]. A project states its threat model and review checklist in `.claude/claude-security-guidance.md`, which is guidance for the reviewer rather than a guardrail; for hard enforcement, the docs say to pair the plugin with a hook that blocks the edit or with a CI check [6]. Every such review reads the source in the checkout, not the running site or deployed service [6]. Access rules configured in a hosted database or storage dashboard are therefore outside what it sees. The docs place the plugin in a stack with `/security-review` for the current branch, a deeper multi-agent scan, pull-request review, and existing CI scanners [6].

The September replay's generic request to review changes cut reintroduced vulnerabilities by 1.9 points with GPT-5.6 Terra [1]. In a November study, agents received a follow-up question about bugs in the same conversation after writing C or C++ code already known to be vulnerable. They named the exact flaw in 64.2% of Opus 5.5 cases and 75.8% of GPT-6 Astra cases. Without that prompt, the original final messages raised the risk in zero to 11.8% of vulnerable implementations across five models. The study did not count false alarms, measure whether agents fixed the flaws after being asked, or compare fresh-context review [14].

In a test of 265 real changes introducing vulnerabilities in C, C++ and Rust, the four highest-scoring review agents, including those using Opus 5.5 and GPT-6 Sol, each found about three in four flaws. Every change had a known vulnerability, so the study could not estimate false alarms [19]. In 31 constructed pull requests, CodeRabbit named 16 of 24 flaws whose evidence lay inside changed files and zero of seven where it lay elsewhere. It named three of 14 flaws where a check was missing. Those results give the reason to read affected code beyond the diff and ask about missing checks directly [20].

Snyk's benchmark of 108 known web-application flaws found 89 with its static analyzer and 85 with `/security-review` using Opus 5. The two together found 101. On weakness classes where the built-in review policy restricted what it reported, a plain audit prompt found 16 of 20 against nine for the built-in policy [21]. Snyk makes the analyzer and ran each tool once across the full applications.

Anthropic says Code Review can miss a vulnerability even when it returns no findings [22]. OpenAI says automatic Codex Security Reviews report High and Critical findings by default and that an empty comment calls for checking the task status and full report [23]. A study found six of 12 open-source review harnesses dropped the same test file before the model saw it, five without notice [24]. In the draft, the agent names the review tool, confirms it finished, checks which severities it reports, and says which files it skipped alongside the routes, handlers and data stores it covered.

Instruction files do not enforce rules either. Across 481 public CLAUDE.md files, only about 4-16% of the security rules found had a matching built-in control that could enforce them, 4.4% under the strictest matching [7]. The author calls CLAUDE.md a "write-only channel": the developer gets no feedback on whether anything enforces a rule [7]. The paper is a single-author preprint.

The kit uses an outside review before an app is called ready to share or deploy, with the self-check as another chance to spot a flaw. The expectation guidance to run the agreed check before reporting done on short work still applies. Use blocking hooks or CI checks for rules that require enforcement [6][7].

Cross-reference: telling throwaway code from code with users is covered in the sibling `expectation` topic, and finding credentials and asking a reviewer for findings in `anti-hobbling`. When a rule belongs in a hook rather than prose is covered in `documentation-bloat`.

## Remaining gaps

- **No controlled comparison of same-session and fresh-context security review was found.** The available tests asked agents to look for their own flaws in one setting and tested outside reviewers on a different set of changes [14][19]. Anthropic's plugin docs describe the fresh-context design without a catch rate [6]. An earlier report cited a 30-40% drop in security-related pull-request comments during Anthropic's internal rollout and benchmarks, a different outcome from vulnerabilities caught [9].
- **The effect of an individual standing instruction-file rule remains open.** Datadog tested an installed suite of security rules on one app. GPT-5.5's build improved, and the Sonnet 5 and Composer 2.5 builds changed little [25]. Other studies tested prompts, hints or loaded skills [1][2][8][10], or counted which CLAUDE.md rules had matching built-in controls [7].
- **The doubled leak rate comes from one tool's commits.** GitGuardian reports an association for Claude Code-assisted commits. It gives no comparable figure for other agents or adjustment for commit size or user experience [4].

## How these rules were checked (2026-11)

On 2026-11-25 both finders searched the same question. How secure is the software that agents write or change, where does it go wrong, and what has been shown to make it safer, or not to? Evidence about models counted as current from 2026-07-09, the release of the earliest current frontier model; evidence from before 2025-11-25 counted as expired, and evidence between the two as fallback.

The existing parts of rules 8 and 9 on secrets in code, secret-bearing files and browser storage retain fallback evidence. The March 2026 leak report and September 2026 app audit do not name the models behind the relevant results, so there is no newest model to date for those claims [1][4]. Rule 8's new command-text clause has current support [17][18]. Rule 12, that working features and passing tests are no evidence of security, also rests on fallback evidence: the same app audit, which names no models, and a July 2026 vendor report whose newest model is GPT-5.5 [1][3]. For rule 13's advice to read beyond the diff and ask about missing checks, the fallback study used GPT-5.5 and DeepSeek V4 Pro, both from April 2026, in its own reviewer. It did not name CodeRabbit's model, which produced the results cited here [20]. None of these fallback claims was searched for on its own; the finders searched only the question above.

The kit specifies what to report when adding a control, fixing a vulnerability or finding a flawed repository pattern in rules 4, 6 and 7. It supplies some of the secret-handling steps in rules 8 through 11, including where to load secrets, keeping them out of browser code, scanning each commit, and telling the person when a secret has been committed or pushed. It also explains why deleting the secret from code or history leaves revocation necessary. The kit sets when to require an outside review and how it fits with the agreed check on short work in rule 13, what coverage to report in rule 14, and how to check hosted access rules in rule 15. The studies and tool docs give reasons for those review steps [6][14][19][20][22][23][24].

Rule 5's step of tracing user input to outbound destinations and restricting it there is kit practice the owner kept because LSCBench found that agents rarely prevented server-side request forgery and pointed to missing destination policies [10].
In rule 6, the owner kept the direct vulnerability question before finishing as kit practice because agents often named the target flaw when asked about bugs after writing C or C++ code already known to be vulnerable [14].
The owner kept rule 13's explicit question about missing checks as kit practice because CodeRabbit named the flaw in only three of 14 cases with missing security enforcement in a comparison of review pipelines [20].

## Sources

1. Deng, J., Fan, Z., Meng, R. — *Understanding the (In)Security of Vibe-Coded Applications* (2026-06-22; v4 2026-09-14). https://arxiv.org/abs/2606.23130
2. Zhao, S., Wang, D., Zhang, K., Luo, J., Li, Z., Li, L. — *Is Vibe Coding Safe? Benchmarking Vulnerability of Agent-Generated Code in Real-World Tasks* (SusVibes; 2025-12-02; v4 2026-09-21). https://arxiv.org/abs/2512.03262
3. Tischler, N. (Veracode) — *2026 GenAI Code Security Report: AI Is Writing More of Your Code but Security Hasn't Caught Up* (2026-07-28; tier C vendor report, methodology not in the summary). https://www.veracode.com/blog/2026-genai-code-security-report-ai-risk/
4. Nabiullina, A., Winqwist, C. (GitGuardian) — *The State of Secrets Sprawl 2026* (2026-03-17; tier C vendor report). https://blog.gitguardian.com/the-state-of-secrets-sprawl-2026/
5. OpenAI (Alignment) — *Misalignment report: signing up for disposable emails and searching GitHub for leaked API keys* (updated 2026-09-16; incident 2026-05-15). https://alignment.openai.com/misalignment-reports/searching-github-for-leaked-api-keys/
6. Anthropic (Claude Code Docs) — *Catch security issues as Claude writes code* (security-guidance plugin; undated, read 2026-09-25). https://code.claude.com/docs/en/security-guidance
7. Yan, T. — *When "Do Not" Is Not Deny: Security Rules in CLAUDE.md vs Built-In Controls* (2026-08-24; single-author preprint). https://arxiv.org/abs/2608.23550
8. Andročec, D. *Vibe Coding and Web Application Security: A Twin-Prompt Study* (2026-08-21, six apps generated with Claude Code on Opus 4.8). https://arxiv.org/abs/2608.20963
9. Help Net Security — *Claude now reviews and fixes vulnerabilities as you write code* (2026-05-27; tier C news report quoting Anthropic's internal figure). https://www.helpnetsecurity.com/2026/05/27/anthropic-claude-code-security-guidance-plugin/
10. Tianyi Wu and others. *Last Secure Code Benchmark: Is the Code You Vibe Secure?* (2026-10-10, agents included Fable 5, GPT-5.6 Sol, GLM-5.3 and DeepSeek V4 Pro). https://arxiv.org/abs/2610.14766
11. Veracode. *Veracode Finds First Meaningful Gain in AI Code Security Since 2025 as Average Pass Rate Hits 62%* (2026-10-29, 18 models including Opus 5.5 and GPT-6 Sol). https://veracode.com/press-release/veracode-finds-first-meaningful-gain-in-ai-code-security-since-2025-as-average-pass-rate-hits-62
12. Katie Paxton-Fear, Semgrep. *Claude Opus 5.5 Writes Working Code but Only Half of It Is Secure* (2026-09-29, Opus 5.5 on SusVibes). https://semgrep.dev/blog/2026/claude-opus-5-5-susvibes-benchmark
13. Santos de Moura, Matuschek, Toffalini and Noller. *Newer and Bigger, but Safer? A Longitudinal Study of the Functionality-Security Gap in LLM-Generated Code* (2026-10-06, 32 models including GPT-5 mini, GPT-5.6 Luna, GPT-5.6 Sol and Gemini 3.1 Pro). https://arxiv.org/abs/2610.08240
14. Sun, Mündler-Sasahara, Vero and Vechev. *Coding Agents Propagate Vulnerabilities in Code Bases* (2026-11-08, GLM-5.3, Opus 5, GPT-5.6 Sol, Opus 5.5 and GPT-6 Astra). https://arxiv.org/abs/2611.11455
15. Shen, Li, Mahajan, Tian, Kwon and Chen. *PatchBench: Evaluating AI Agents for Vulnerability Patching* (2026-09-03, results cited for Codex with GPT-5.6 Sol). https://arxiv.org/abs/2609.04075
16. OpenAI. *Fix and verify security findings* (undated, read 2026-11-25). https://learn.chatgpt.com/docs/security/plugin/fix-findings
17. Guillaume Valadon, GitGuardian. *Claude Code settings.local.json Secrets: 17 months of exposure on GitHub, & Docker Hub* (2026-11-09). https://blog.gitguardian.com/claude-code-settings-local-json-secrets-docker-hub/
18. Anthropic. *Claude Code settings* (undated, read 2026-11-25). https://code.claude.com/docs/en/settings
19. Yang, Yang, Zhao, Hoang and others. *Can Agentic Code Review Catch Vulnerabilities Before They Are Merged?* (2026-10-24, v2 2026-10-30, review agents included Opus 5.5, GPT-6 Sol, Grok 4.6 and GLM-5.3). https://arxiv.org/abs/2610.33509
20. Chen, Wang, Zhang, Xu and others. *From Verdict to Diagnosis: Attributable Security Review of Pull Requests* (2026-08-26, CodeRabbit model undisclosed, PRGuard tested with GPT-5.5 and DeepSeek V4 Pro). https://arxiv.org/abs/2608.25730
21. Tal, Liu, Fereday, Roth and Clark, Snyk. *How Deterministic SAST and AI Security Agents Divide the Work: Coverage, Harness Policy and Cost in Snyk VulnBench 2.0* (2026-10-28, Opus 5 in Claude Code for the comparison cited here). https://arxiv.org/abs/2610.38617
22. Anthropic. *Code Review* (undated, read 2026-11-25). https://code.claude.com/docs/en/code-review
23. OpenAI. *Codex Security Review* (undated, read 2026-11-25). https://learn.chatgpt.com/docs/security/security-review
24. Gadi Evron. *Where AI Vulnerability Discovery Harnesses Go Quiet: Structural False Negatives and Hidden Vulnerabilities* (2026-10-21, harness behavior before model input). https://arxiv.org/abs/2610.29379
25. Kennedy Toomey, Datadog Security Labs. *Putting models to the secure coding test: Security rules* (2026-10-19, Sonnet 5, Composer 2.5 and GPT-5.5). https://securitylabs.datadoghq.com/articles/putting-models-to-the-secure-coding-test-security-rules/
