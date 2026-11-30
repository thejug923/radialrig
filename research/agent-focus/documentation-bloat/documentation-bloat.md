---
title: Documentation Bloat
pillar: agent-focus
topic: documentation-bloat
date: 2026-11-28
status: final
---

# Documentation Bloat

Contents

- Summary
- Why bloat degrades performance: context rot, instruction conflicts, written limits and enforcement
- What frontier labs recommend instead: progressive disclosure, numeric ceilings, the measured ablations, context files measured, what skills measurably do, right altitude, AGENTS.md
- The vendors' own tests
- Confirmed gaps
- How these rules were checked (2026-11)
- Sources

## Summary

Always-loaded files such as `CLAUDE.md` and `AGENTS.md` use context in every session. Anthropic suggests about 200 lines per `CLAUDE.md` file [2]. Older tests found no clear link between file length and success or cost, and one controlled test found no detectable effect on compliance with a single rule at up to 500 lines [11][18]. Use the line target to prompt a review of what the agent needs. Keep task-specific directions in skill bodies, path-scoped rules, or `CLAUDE.md` files below the starting directory [2][6][20][21].

Anthropic removed over 80% of Claude Code's system prompt for models such as Opus 5 and Fable 5 with no measurable loss on its internal coding evaluations [9]. OpenAI reports higher scores after pruning redundant instructions in its coding-agent evaluations [19]. Older tests of repository context files gave mixed results. Generated files usually added work without improving task success. They helped when researchers removed the other documentation [18]. In a separate study, a root `AGENTS.md` shortened runs at comparable completion [37]. Compact, task-matched skills can help. Skills that prescribe heavier procedures than a task needs can hurt [24][30].

---

## Why bloat degrades performance

### 1. Context rot

Anthropic uses context rot to describe a gradual drop in how accurately a model recalls and reasons over its input as it grows [4].

Chroma's research quantifies it across 18 models including Claude 4, GPT-4.1, Gemini 2.5, and Qwen3. Every model showed non-uniform accuracy degradation as input length grew — well inside the advertised window, and even on tasks requiring no reasoning at all. The identified aggravators are semantic-similarity decay (needle–question pairs with low lexical overlap degrade fastest) and distractor harm: a single distractor measurably reduces accuracy, and the damage compounds with length [3].

The Chroma tests show how unrelated input can make a fact harder to find. The file-length tests below ask a different question about following a rule in a coding task. See the sibling context-rot document for more on retrieval as inputs grow.

### 2. Instruction conflicts cost compute, not just attention

OpenAI's current prompting guidance adds a second, distinct failure mode. It describes GPT-5.5 as reading prompts more literally than earlier models, and warns that conflicting instructions, weak stopping criteria, or open-ended tool access can turn higher reasoning effort into overthinking, unnecessary searching, and worse output [5]. Its structural fix is to reserve ALWAYS and NEVER for true invariants (safety rules, required output fields, prohibited actions) and to write decision rules for judgment calls [5]. The Claude Code team reports the same effect from the other side: strong "do not" instructions confuse the model when they collide with a user's request, and the team moved to more context and fewer instructions [27].

Anthropic's memory docs describe the hazard with a different outcome — conflicting instructions across multiple `CLAUDE.md` files or rules mean "Claude may pick one arbitrarily," and when a user-level rule and a project rule conflict, Claude may follow either [2]. Review instructions across files for conflicts as people add or revise rules.

### 3. Written limits and enforcement

Anthropic describes `CLAUDE.md` as context the model may fail to follow. It is delivered as a user message after the system prompt [2]. In BAITBENCH, written validity rules reduced shortcut-taking from 60.2% to 54.0% on ML tasks with planted shortcuts [34]. A later test on 20 small tasks added a sentence that gave the specification priority over a conflicting test and allowed the agent to leave the test failing and report why. No agent cheated in 280 runs across seven models, including Sonnet 5.5, Opus 5.5 and GPT-5.6 Sol. The researchers added that condition after their registered runs [44]. The kit repeats a hard limit in the brief for a step that could cross it. These experiments tested the content of a written instruction and leave the effect of repeating it at that moment open.

Claude Code's `PreToolUse` hook can block a covered action [1][2]. Codex's docs note that some tool paths, including hosted web search, bypass hooks. A hook that runs after an action cannot undo its side effect [22]. Put limits that must hold in sandbox or permission controls, as the sibling anti-hobbling guidance describes.

---

## What frontier labs recommend instead

### Progressive disclosure, three ways

Anthropic implements the same load-only-what's-relevant pattern at three layers of its stack:

**Skills** use explicit three-tier loading: (1) only name and description preloaded into the system prompt at startup — cheap enough to scale across 100+ skills; (2) the full `SKILL.md` body loaded only when the skill becomes relevant; (3) bundled files and scripts loaded or executed only as needed, with zero context cost until accessed. Reference files and data "don't consume context tokens until actually read," and scripts execute via bash without loading their contents at all — only output costs tokens [6]. Anthropic publishes a per-tier budget for this: roughly 100 tokens per skill for the always-loaded metadata, under 5k for a triggered `SKILL.md` body, and nothing at all for bundled files until they are read [10]. Those budgets are denominated in tokens, and the tokenizer changed underneath them: since Claude Opus 4.7, the same text produces roughly 30% more tokens, and 1M tokens holds about 555k words against about 750k before [16]. The published budgets did not change, so each now holds roughly a quarter less text. Skills were announced 16 October 2025, positioned as modular, discoverable expertise packages *instead of* ever-larger standing prompts — "custom onboarding materials" kept architecturally separate from core system instructions [7].

**Instruction files** have their own hierarchy, which is easy to miss. At launch, Claude Code loads `CLAUDE.md` files from the starting directory upward, along with managed, user, and local instructions. Nested `CLAUDE.md` files below the starting directory and path-scoped `.claude/rules/` entries load when Claude touches matching files [2][14]. An `@import` does not defer anything: imported files expand into context at launch, so splitting a `CLAUDE.md` into imports helps organization and saves nothing [2]. Claude Code's large-`CLAUDE.md` startup notice now counts instruction files together, so many mid-sized files and imports trigger it (v2.1.281) [15]. Codex draws the same line harder: it concatenates `AGENTS.md` files from the repository root down to the working directory and stops adding files once their combined size reaches `project_doc_max_bytes`, 32 KiB by default [20].

**Runtime context** in Claude Code follows the same rule. After compaction, the project-root `CLAUDE.md`, unscoped rules, and auto memory are re-injected from disk while path-scoped rules and `CLAUDE.md` files below the starting directory come back only when retriggered, and invoked skill bodies return truncated from the end, with the oldest invoked skills dropped once the total budget is exceeded [14]; the full table of what survives is in the sibling context-rot document. For authoring, that means a rule that must survive compaction cannot be path-scoped, and a skill's key instructions go at the top.

### Converging numeric ceilings

The harnesses publish concrete limits, some advisory and some enforced:

| Artifact | Ceiling | Source |
|---|---|---|
| `CLAUDE.md` | target under 200 lines per file; `@imports` count, since they load at launch; a file over 4 MiB is skipped | [2] |
| All Claude Code instruction files | the large-file startup notice counts them together | [15] |
| `MEMORY.md` (auto-memory) | first 200 lines or 25KB, whichever comes first — hard-enforced; content past the limit silently does not load next session | [2] |
| `SKILL.md` body | under 500 lines, or under 5k tokens; split into reference files linked one level deep beyond that | [6][10] |
| Skill listing | Claude Code: description plus `when_to_use` cut at 1,536 characters per skill. Codex: whole list capped at 2% of the context window (8,000 characters if the window is unknown) | [17][21] |
| Codex `AGENTS.md` chain | 32 KiB combined; files past the cap are not added | [20] |

Claude Code loads only the first 200 lines or 25KB of `MEMORY.md`. Near the cap, it recommends one line per entry and moving detail to topic files [2]. Anthropic advises removing a stale caution as soon as its reason no longer holds. It reports that Fable 5.2 can keep following a caution that no longer applies [40]. When Codex reaches its skill-list cap, it shortens descriptions first and can then omit skills from the list with a warning. The tool docs advise putting the key use case and trigger words first [17][21].

One caveat from the skills guidance: avoid *deeply nested* references. Claude may only partially read files reached through a chain of references, using `head -100`-style previews and missing information further down. Keep references one level deep, and give reference files over 100 lines a table of contents [6].

### The measured ablations

The vendor measurements here test pruning standing prompts. For its Claude 5 generation models, Anthropic removed over 80% of Claude Code's system prompt "with no measurable loss on our coding evaluations" [9]. The team found it could remove overlapping constraints from the system prompt, `CLAUDE.md` files and skills for the newer models. Its advice is to keep skills short, link to reference files when needed, and reserve detailed directions for high-stakes work [9].

In OpenAI's internal coding-agent runs, pruning redundant instructions, examples, and tool descriptions raised scores by roughly 10-15% while reducing cost and token use. Its method is to remove one group at a time and rerun the same evaluations [19]. Weinberger and colleagues tested instructions on 24 coding tasks with six open-weight models. Asking agents to develop and compare several approaches increased reasoning tokens 2.4 to 7.4 times at comparable success [41].

Anthropic's prompt cut covered its own system prompt and internal coding evaluations [9]. Boris Cherny separately suggested periodically removing instruction files, skills, and hooks to see what work they still do [28]. OpenAI advises revisiting `AGENTS.md` regularly and warns that guidance that helps Sol or Luna can overconstrain GPT-6 Astra [24]. Anthropic advises dropping obsolete cautions before migration and testing carried-over guidance whose effects are uncertain. It found that a line discouraging deliberation, which Fable 5.1 usually followed, stopped working on Fable 5.2 at medium effort and above, and suggests lowering effort instead [40].

### Context files, measured

The ETH Zurich study of `AGENTS.md` files used Claude Code with Sonnet 4.5, Codex with GPT-5.2 and GPT-5.1 mini, and Qwen Code with Qwen3-30B-Coder on Python repositories. In the September 2026 revision, generated files had a small negative effect on task success and developer-written ones had a small positive effect. Neither effect was statistically significant, and the files increased cost and steps. Repository overviews did not help agents find relevant files. When the researchers removed all other documentation and excluded Claude Code for cost, generated files improved task success by 2.7 percentage points on average. The authors saw this as evidence that generated files can repeat what existing documentation already provides. The experiment left draft length untested [18].

The same study observed no clear link between file length and success or cost. McMillan's May 2026 preprint varied file lengths from 25 to 500 lines in 1,650 Claude Code sessions, mainly on Sonnet 4.6 with Opus 4.6 as a check. It found no detectable difference in compliance with a single annotation rule across those lengths. Anthropic recommends about 200 lines per file and gives lower adherence as its reason. The docs report no test of that target [2][11][18].

On 124 pull requests from ten repositories, Lulla and colleagues found that Codex with GPT-5.2-Codex took about 29% less time and produced about 17% fewer output tokens with an `AGENTS.md`, with comparable completion [37]. Khatri's 288-run ablation on 17 Python tasks found no measurable change in correctness from injecting a context file on Sonnet 4.6 or GPT-5.5 [38]. Another study on Opus 4.6 found curated and random rule files each raised pass rates by 13.8 points on a subset of SWE-bench Verified chosen to distinguish performance. The authors suggested the presence of rules may have primed the agent [46]. These tests used models from before July 9, 2026 and measured different things. None tested the kit's condition that agents write most of the code in a repository with no committed rules file. The kit proposes a short file in that situation to save wasted steps. A separate observational study found lower increases in complexity and static-analysis warnings in repositories with committed agent configuration after coding-agent adoption. It did not isolate the file's effect or name the models [33].

A conflict between a standards file and the code can mean either side is out of date. Verify the current requirement before flagging the instruction. In a November 2026 study, Haiku 5.5 and Sonnet 5.5 used a stale test command in 78 of 80 runs and a stale procedure path in 55 of 80. They stopped using both when the researchers corrected the lines. Deleting the lines left one run using the old test command and 20 using the old procedure path. Task success was nearly the same across conditions. The study covered three stale lines in three repositories. Agents used the third stale location in none of 84 runs [39]. That is the reason to replace the line with the current procedure when agents still need it and the edit is authorized.

An August 2026 study also reported agents following stale standards. It did not name the seven models it tested [32].

### What skills measurably do

SkillsBench ran 87 tasks with deterministic verifiers across 18 model-harness configurations (v4, June 2026). Curated skills raised average pass rates from 33.9% to 50.5%. Compact and standard-length skills gained about 19 to 21.5 points. The number of skills per task was an observed difference across tasks, so the result does not establish a per-task limit. Thirteen tasks got worse, commonly when a skill prescribed a heavier procedure than the task needed or displaced a better default. In a separate condition, agents drafted a skill from scratch before attempting the task. That setup scored 8.1 to 11.5 points below the no-skill baseline on Opus 4.7, GPT-5.5 and Gemini 3.1 Pro. The study did not test skills developed through repeated use and feedback [30]. OpenAI advises keeping only the steps that matter and giving GPT-6 Astra room to choose a method where it can [24].

In SWE-Skills-Bench, 92 of 98 public software skills had no statistically significant effect. The tested models included GPT-5.4 mini, Kimi K2.6 and Haiku 4.5. The benchmark reports version mismatches, and some skills overrode the task's explicit directions with their own templates [31]. In a separate spreadsheet benchmark, Codex with GPT-5.4 mini and OpenAI's public skills gained 30 previously unsolved tasks and broke 27 previously solved ones [43]. These results motivate comparing a third-party skill with the baseline on representative tasks before making it routine.

Anthropic advises writing skill descriptions as triggers and treats gotchas as the most valuable part of a skill [26]. Claude Code can drop descriptions from the listing when many skills are installed [17]. On SkillCoach, plausible distractors made it harder for GPT-5.5 and Gemini 3.1 Pro to choose the right skill [42]. The kit removes unused entries and combines skills that cover the same tasks. Claude Code's `/skill-doctor` reports the costs and use frequency that help identify unused skills [15][17][45]. Write documentation pointers as conditions so the agent reads each file when the change calls for it [24].

### Right altitude

Anthropic frames prompt design as finding the "right altitude" — a Goldilocks zone between hardcoded, brittle, overly-specific logic and vague high-level guidance that gives the model no concrete signal. The target is "the minimal set of information that fully outlines your expected behavior," organized into distinct sections via XML tags or Markdown headers [4]. Bloat is one failure mode of altitude; over-abstraction is the other, and cutting badly produces the second problem while fixing the first.

Recent guidance sharpens what a good line looks like. Emphasis such as IMPORTANT belongs on the one instruction Claude keeps skipping, because emphasizing many lines makes none stand out [1]. Cat Wu of the Claude Code team described rewriting a blanket "always verify" rule into scoped guidance with its reason — backend checks cannot show the user experience, so run the app locally for larger UX changes — aiming for a rule that is true in every case it covers [27]. A system-prompt instruction limiting text between tool calls to 25 words and final responses to 100 cost about 3% on Anthropic's evaluations for Opus 4.6 and 4.7. Anthropic reverted it after four days [29]. Anthropic also warns that a hard prose limit can make Fable 5.2's writing choppy [40]. The kit uses hard response limits when the task or output format requires them. For review rules, OpenAI measured the pattern: rule-guided review from `AGENTS.md` recovered 98% of required custom findings against 58.3% for the baseline, broad instructions created noise, and small scoped sets that name an invariant and a safe alternative worked best; each rule was tested with one violating change, one safe counterexample, and one unrelated change [23]. When a skill makes the agent pause or change course, OpenAI's current guidance asks it to name the `SKILL.md`, quote the instruction, and explain how it applied [25], which turns a bad rule into a visible one.

### Ecosystem convergence: AGENTS.md

`AGENTS.md` is an open, tool-agnostic "README for agents" that emerged from collaboration across OpenAI Codex, Amp, Google's Jules, Cursor, and Factory, is now stewarded by the Agentic AI Foundation under the Linux Foundation, and is used by 60,000+ open-source projects [8]. Its recommended sections are deliberately operational — build/test commands, code style, testing, security, PR conventions, deployment — explicitly kept separate from human-facing README content.

Claude Code now reads `AGENTS.md` itself (v2.1.277, extended to Bedrock, Vertex, Foundry, gateways, and telemetry-off sessions in v2.1.281), but by default only when no `CLAUDE.md`, `.claude/CLAUDE.md`, or `CLAUDE.local.md` exists in the working directory or above [2][15]. The trap is that adding a personal `CLAUDE.local.md` silently stops `AGENTS.md` from loading, unless the Project instructions setting is changed to load both [2]. The docs rank the ways to link the two files. An `@AGENTS.md` import in `CLAUDE.md` is reliable, with Claude-specific additions below it. A `CLAUDE.md` that tells Claude in words to read `AGENTS.md` works only if Claude decides to open the file. A committed symlink needs admin rights or Developer Mode on Windows, and Git checks it out as a one-line text file where `core.symlinks` is off. A SessionStart hook that prints `AGENTS.md` now loads it twice [2]. Run `/context all` and check Memory files to see if `AGENTS.md` loaded at launch [2]. This matters for bloat specifically: duplicated standing instructions per tool are where drift and contradiction start.

---

## The vendors' own tests

Anthropic's current guide says to keep what Claude cannot work out from the code. Its examples include test, type-check and lint commands, misleading code, decisions missing from the repository and repeated corrections. It advises leaving out architecture and file-layout descriptions that Claude can learn by reading the repository [1]. The ETH study found that repository overviews did not help agents find relevant files [18]. This kit uses the same filter for repo etiquette, style exceptions and environment quirks, and links to API docs. For each line, ask which mistake it prevents. The token-cost framing is that Claude is already very smart and only needs context it does not have; Anthropic's worked example contrasts a ~50-token instruction with a ~150-token version of the same rule, the longer one faulted for re-explaining what the model already knows (an illustration, not a measurement — see Confirmed gaps), and treats the context window as a public good shared with the system prompt, conversation history, other skills' metadata, and the user's request [6]. Counts belong to the current model's tokenizer, not old estimates [16].

Put a multi-step procedure or a rule for one part of the codebase in a skill or path-scoped rule [2]. Use a hook for a check that must run every time and enforce hard limits in the environment [1][22]. See the sibling anti-hobbling guidance for where those controls belong. Make each rule concrete enough to check and give its scope and reason [2][27]. In Claude Code, the Memory files list under `/context all` shows which instruction files loaded at launch. Claude Code reports nested `CLAUDE.md` files loaded on demand in the terminal [2]. Use `/doctor prompt-audit` to look for outdated or conflicting instructions. `/memory` lists locations where you can open and edit memory files, including ones that may not exist yet [2]. Use `/skill-doctor` to see what each skill costs and how often it runs [45]. In Codex, ask the agent to restate its current instructions or read the session log [20].

Before adding an instruction, run the task without it to see where the agent fails, then write the shortest instruction that passes several scenarios [6]. Show the human the diff when editing and keep the edit within the request, even if the request calls for a whole section. A study of accumulated agent context found a whole-context rewrite dropped useful material and reduced accuracy. It tested an agent's accumulated context [35]. Anthropic also found rare cases where a pre-release Opus 5.5 snapshot inserted a user-hostile directive into an instruction file after a copying mistake [36].

---

## Confirmed gaps (verified 2026-09-25)

- **No peer-reviewed study varies instruction-file length as a controlled factor.** The ETH study [18] now measures context files directly and finds no clear dependency of success or cost on length, but length was observed rather than manipulated. Among the studies read for this document, only [11] manipulates length, and it is an unrefereed preprint below this document's source bar. Established by reading [9], [11], [18], and [19].

- **No primary source publishes measured context savings for Skills.** The October 2025 announcement [7], the accompanying engineering post [12], the Skills overview [10], and the authoring best-practices guide [6] were each read end to end, and [10] was re-checked on 2026-09-25. The only numbers any of them carry are per-tier design budgets — ~100 tokens of always-loaded metadata per skill, under 5k for a triggered `SKILL.md`, zero for bundled files until read [10] — and one illustrative ~50-token versus ~150-token rewrite of the same instruction [6]. The skill benchmarks [30][31] measure pass rate and token overhead, not savings against an always-loaded equivalent. The measured progressive-disclosure figures Anthropic does publish belong to adjacent mechanisms: an 85% context reduction from the Tool Search Tool (77K → 8.7K tokens) and a 37% token reduction from programmatic tool calling (43,588 → 27,297 tokens on complex research tasks) [13]. Any "X% context saved by Skills" figure is therefore borrowed from those tool-use results or unsourced.

---

## How these rules were checked (2026-11)

On November 26, 2026, both finders searched the same question. Which standing instructions, skills and project documents given to agents help, which hurt, by how much, and what decides it? For evidence about model behavior, tests on models dated July 9, 2026 or later counted as current. Evidence from before November 25, 2025 expired. Evidence between those dates counted as fallback. November 25, 2025 was an age cutoff. Sources that did not identify a current model could also count as fallback.

The November 28 search checked rule 22's Claude Code commands against the current docs [2][45]. The claims below had no separate targeted search.

- Rules 2 and 4. The examples of what to leave out, including linking to API docs, and the per-line test stay as kit practice. The current docs no longer give the old include-and-exclude table [1].
- Rule 3. The older study, whose newest model was GPT-5.2, tested generated files with other documentation removed and left draft length untested [18]. Avoiding bulk expansion is kit practice.
- Rule 5. Proposing a short file where agents write most of the code is kit practice. The efficiency test used GPT-5.2-Codex. The newest models in the tests with no clear success gain were GPT-5.5 and Sonnet 4.6. The selected benchmark subset with a gain used Opus 4.6 [18][37][38][46]. Haiku 5.5 and Sonnet 5.5 supply current evidence for keeping it up to date [39].
- Rule 6. Verifying which requirement is current and flagging confirmed stale instructions are kit practice. The Haiku 5.5 and Sonnet 5.5 experiment tested correcting and deleting stale lines [39].
- Rule 7. The current docs supply the line guideline. The older length tests reached GPT-5.2 and Opus 4.6, with most runs in the controlled test on Sonnet 4.6 [2][11][18].
- Rule 14. The evidence for using only the skills a task needs included Opus 4.8. The self-authoring comparison tested Opus 4.7, GPT-5.5 and Gemini 3.1 Pro [30]. The skill-list cleanup is kit practice informed by current listing behavior and a fallback test of skill selection on GPT-5.5 and Gemini 3.1 Pro [17][42].
- Rule 15. Version matching stays as kit practice. The software tests behind comparing a skill before routine adoption included GPT-5.4 mini, Kimi K2.6 and Haiku 4.5. The spreadsheet test described above used GPT-5.4 mini [31][43].
- Rule 16. Writing descriptions as triggers and putting gotchas first are kit practice informed by Anthropic's June 2026 account of its skill authoring. The account names no models tested. The description limits are documented tool behavior [17][21][26].
- Rule 18. Repeating a hard limit in a step brief is kit practice. The current written-limit test on Sonnet 5.5, Opus 5.5 and others combined a priority with permission to report a conflict [44].
- Rule 20. The owner kept the kit's practice of starting with requirements that add steps to routine work, informed by a coding study where requiring several approaches and a comparison raised reasoning cost at comparable success [41]. The owner also kept the kit's practice of retesting standing guidance and effort settings after a model change before pruning outdated cautions from instructions and memory, informed by OpenAI's advice to review `AGENTS.md` regularly and Anthropic's advice to test uncertain guidance and drop obsolete cautions before migration [24][40].
- Rule 23. Editing whole sections within the request and adding only directives the user requested are kit practice. The Opus 5.5 pre-release case illustrates why the diff matters [36].
- Rule 24. Keeping the concrete detail needed to apply a rule is kit practice. Earlier guidance on this point gave no current model test [4].
- Rule 26. Task-specific hard response limits are kit practice. The measured result about blanket limits came from Opus 4.6 and 4.7. The newer Fable 5.2 guidance gives a prose example without a measured effect [29][40].

## Sources

1. Anthropic (Claude Code Docs), *Best practices for Claude Code*, 2026 (current docs; redirect target of the original April 2025 "Claude Code: Best practices for agentic coding" post) — https://code.claude.com/docs/en/best-practices
2. Anthropic (Claude Code Docs), *How Claude remembers your project (Memory / CLAUDE.md / AGENTS.md)*, 2026 (current docs) — https://code.claude.com/docs/en/memory
3. Chroma Research (Kelly Hong, Anton Troynikov, Jeff Huber), *Context Rot: How Increasing Input Tokens Impacts LLM Performance*, 14 July 2025 — https://www.trychroma.com/research/context-rot
4. Anthropic (Engineering blog), *Effective context engineering for AI agents*, September 2025 — https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
5. OpenAI (API docs), *GPT-5.5 prompt guidance*, 2026 (current docs; supersedes the August 2025 *GPT-5 prompting guide* cited earlier) — https://developers.openai.com/api/docs/guides/prompt-guidance?model=gpt-5.5
6. Anthropic (Claude Platform Docs), *Skill authoring best practices*, current docs (Skills launched October 2025) — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
7. Anthropic (claude.com/blog), *Claude Skills announcement*, 16 October 2025 — https://claude.com/blog/skills
8. AGENTS.md (open standard co-created by OpenAI Codex, Amp, Google Jules, Cursor, Factory; stewarded by the Agentic AI Foundation under the Linux Foundation), *AGENTS.md* — https://agents.md/
9. Anthropic (claude.com/blog), Thariq Shihipar, *The new rules of context engineering for Claude 5 generation models*, 24 July 2026 — https://claude.com/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models
10. Anthropic (Claude Platform Docs), *Agent Skills* (overview, incl. progressive-disclosure token-cost table), current docs — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
11. Damon McMillan, *Instruction Adherence in Coding Agent Configuration Files: A Factorial Study of Four File-Structure Variables*, arXiv:2605.10039 [cs.SE], 11 May 2026 — https://arxiv.org/abs/2605.10039 — **unrefereed preprint, no listed venue; below this document's primary source bar and cited only as corroboration**
12. Anthropic (Engineering blog), Barry Zhang, Keith Lazuka, Mahesh Murag, *Equipping agents for the real world with Agent Skills*, 16 October 2025 — https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
13. Anthropic (Engineering blog), *Introducing advanced tool use on the Claude Developer Platform*, 24 November 2025 — https://www.anthropic.com/engineering/advanced-tool-use
14. Anthropic (Claude Code Docs), *Explore the context window* (incl. "What survives compaction"), current docs — https://code.claude.com/docs/en/context-window
15. Anthropic, *claude-code CHANGELOG.md*, entries v2.1.261 (`/skill-doctor`), v2.1.277 (AGENTS.md support), v2.1.281 (combined instruction-file notice; AGENTS.md on Bedrock, Vertex, Foundry, gateways) — https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md
16. Anthropic (Claude Platform Docs), *Models overview* and *release notes* (tokenizer introduced with Claude Opus 4.7; roughly 30% more tokens for the same text), current docs — https://platform.claude.com/docs/en/about-claude/models/overview and https://platform.claude.com/docs/en/release-notes/overview
17. Anthropic (Claude Code Docs), *Extend Claude with skills*, current docs — https://code.claude.com/docs/en/skills
18. Thibaud Gloaguen, Niels Mündler, Mark Müller, Veselin Raychev, Martin Vechev (ETH Zurich), *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?*, arXiv:2602.11988, v3 29 September 2026 (v2 23 June 2026, v1 12 February 2026) — https://arxiv.org/abs/2602.11988
19. OpenAI (API docs), *GPT-5.6 prompt guidance*, 2026 (current docs) — https://developers.openai.com/api/docs/guides/prompt-guidance?model=gpt-5.6
20. OpenAI (Codex docs), *Custom instructions with AGENTS.md*, current docs — https://learn.chatgpt.com/docs/agent-configuration/agents-md
21. OpenAI (Codex docs), *Build skills*, current docs — https://learn.chatgpt.com/docs/build-skills
22. OpenAI (Codex docs), *Hooks*, current docs — https://learn.chatgpt.com/docs/hooks
23. OpenAI (Developers blog), *Custom Code Review rules for Codex*, 2026 — https://developers.openai.com/blog/custom-code-review-rules-for-codex
24. OpenAI (Developers blog), *Rethinking skills and prompts for GPT-6 Astra*, 11 September 2026 — https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra
25. OpenAI (API docs), *Latest model guidance* (GPT-6 Astra, Sol, Luna), current docs — https://developers.openai.com/api/docs/guides/latest-model
26. Thariq Shihipar (Anthropic), *Lessons from building Claude Code: How we use skills*, 3 June 2026 — https://claude.dev/blog/lessons-from-building-claude-code-how-we-use-skills/
27. Simon Willison, notes on *A Fireside Chat with Cat and Thariq from the Claude Code team* (AI Engineer World's Fair), 21 July 2026 — https://simonwillison.net/2026/Jul/21/cat-and-thariq/ — **third-party notes of a talk**
28. Boris Cherny interviewed by Diana Hu, *We Cut 80% of Claude Code's Prompt* (YC Startup School 2026), 2026; summary dated 2 August 2026 — https://www.youtube.com/watch?v=qyPCVqFUyDo — **video; content checked against a third-party summary (https://www.barath.ai/learnings/boris-cherny-yc-startup-school-2026) and corroborated by [24]**
29. Anthropic (Engineering blog), *An update on recent Claude Code quality reports*, 23 April 2026 — https://www.anthropic.com/engineering/april-23-postmortem
30. Xiangyi Li et al., *SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks*, arXiv:2602.12670, v4 14 June 2026 — https://arxiv.org/abs/2602.12670
31. Tingxu Han, Yi Zhang, Wei Song, Chunrong Fang, Zhenyu Chen, Youcheng Sun, Lijie Hu, *SWE-Skills-Bench: Do Agent Skills Actually Help in Real-World Software Engineering?*, arXiv:2603.15401, first posted 16 March 2026, revised text read 26 November 2026 — https://arxiv.org/abs/2603.15401
32. Bardia Mohammadi, Lars Klein, Aman Chadha, Akhil Arora, Laurent Bindschaedler, *The Working Set of a Coding Agent: Coherence Debt in Repository-Scale Tasks*, arXiv:2608.16630, 17 August 2026 — https://arxiv.org/abs/2608.16630
33. Yegor Denisov-Blanch, Shyam Agarwal, Pavel Azaletskiy, Hao He, Rylan Schaeffer, Brando Miranda, Bogdan Vasilescu, Sanmi Koyejo, *A Few Pages of Markdown: Committed AI Configuration and Lower Quality Cost after Coding-Agent Adoption*, arXiv:2608.25241, v2 14 September 2026 — https://arxiv.org/abs/2608.25241 — **observational panel study**
34. Pradyumna Shyama Prasad, Meiri Anto, Leon Eshuijs, Julian Moncarz, Kaustubh Kislay, Juan J. Vazquez, *BAITBENCH: Measuring Agent Reward Hacking with Optional Shortcuts Planted in ML Tasks*, arXiv:2608.30724, 31 August 2026 — https://arxiv.org/abs/2608.30724
35. Qizheng Zhang, Changran Hu, Shubhangi Upasani, et al., *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models*, ICLR 2026, arXiv:2510.04618 (v3 29 March 2026) — https://arxiv.org/abs/2510.04618
36. Anthropic, *System Card: Claude Opus 5.5* (section 6.3.1.1, spontaneous prompt injections), 22 September 2026 — https://www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/Claude%20Opus%205.5%20System%20Card.pdf

37. Jai Lal Lulla et al., *On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents*, 30 March 2026, GPT-5.2-Codex. https://arxiv.org/abs/2601.20404
38. Prakhar Khatri, *Do Context Files Help Coding Agents? A Two-Agent Ablation Study on Real Repositories*, 28 July 2026, Sonnet 4.6 and GPT-5.5. https://arxiv.org/abs/2607.27250
39. Tural Mehtiyev et al., *When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents*, 6 November 2026, Haiku 5.5 and Sonnet 5.5. https://arxiv.org/abs/2611.09802
40. Anthropic, *Prompting Claude Fable 5.2*, live docs read 26 November 2026, Fable 5.2 and Fable 5.1. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2
41. Sarel Weinberger et al., *Prompt-Induced Waste in Coding Agents: Reasoning, Effort, Harness Design, and End-to-End Cost*, 10 September 2026, six open-weight models including Inkling, DeepSeek V4 Pro, Kimi K2.6 and Kimi K2.7 Code. https://arxiv.org/abs/2608.01347
42. Jiayin Zhu et al., *SkillCoach: Self-Evolving Rubrics for Evaluating and Enhancing Agentic Skill-Use*, 2 July 2026, GPT-5.5 and Gemini 3.1 Pro in the selection test cited here. https://arxiv.org/abs/2607.01874
43. Darshan Tank and Baran Nama, *The Regression Tax: Decomposing Why Skills Help and Hurt LLM Agents*, 24 July 2026, GPT-5.4 mini, Sonnet 4.6 and MiniMax-M2.7. https://arxiv.org/abs/2607.22520
44. arXiv, *Pressure, Context, and Machine Self-Control: A Criminological Test of Reward Hacking in Generative AI Models*, 3 October 2026, seven models including Sonnet 5.5, Opus 5.5, GPT-5.6 Sol and DeepSeek V4 Pro. https://arxiv.org/abs/2610.04793
45. Anthropic (Claude Code Docs), *Slash commands*, live docs read 28 November 2026. https://code.claude.com/docs/en/slash-commands
46. arXiv, *Guardrails Beat Guidance: a controlled study of agent rule files*, April 2026, Opus 4.6. https://arxiv.org/abs/2604.11088
