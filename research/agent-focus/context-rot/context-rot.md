---
title: "Context Rot"
pillar: agent-focus
topic: context-rot
date: 2026-11-28
status: final
---

Contents

- Summary
- What the research shows: the phenomenon, its mechanism, its magnitude, premature termination, convergent practice, and the measured loss from compaction
- Harness practice the labs document
- Confirmed gaps
- How these rules were checked (2026-11)
- Sources

## Summary

Context rot is the loss of accuracy and recall as input grows. Chroma Research documented it across 18 models in 2025, and Anthropic still tells developers to curate what enters the window [1][3]. Older benchmarks showed steep losses [6][7][13]. GPT-6 Astra lost fewer points than GPT-5.6 Sol as context grew on OpenAI's eight-needle retrieval test [39]. Anthropic's ProgramBench gave Claude models up to 1M tokens for coding tasks [41]. Those runs leave open how much length affects accuracy on the same coding task.

Compaction can drop details, weaken the effect of recent updates, and carry claims the run never established [39][57][58]. Keep standing rules and verified progress in files. Check any summary claim the next step depends on against the original evidence. Focus the context on the work at hand. Fetch material when needed, use a subagent when a short result is worth the extra run, and clear context between unrelated tasks [40][45][56].

---

## What the research shows

### The phenomenon is named, measured, and vendor-acknowledged

Chroma Research's July 2025 study tested 18 models (Claude Opus 4, Sonnet 4, Sonnet 3.7, Sonnet 3.5, Haiku 3.5; GPT-4.1/mini/nano, 4o, 4-Turbo; Gemini 2.5 Pro/Flash, 2.0 Flash; Qwen3-235B/32B/8B) across three task families: extended needle-in-a-haystack (varying needle-question semantic similarity, 0/1/4 distractors, coherent vs. shuffled haystacks), LongMemEval conversational QA (113K-token full prompts vs. ~300-token focused prompts), and a trivially simple "repeat these words back" replication task at 25-10,000 words [1]. The headline finding: models do not process context uniformly, and performance becomes increasingly unreliable as input length grows — *even on tasks that require no reasoning at all* [1].

That last point matters. If a model degrades on copying a word list, the failure is not about task difficulty. It is about length itself.

A Findings of EMNLP 2025 study found that performance fell 13.9% to 85% across five older models as input grew, even when irrelevant tokens were replaced by whitespace or masked out and all the evidence sat immediately before the question. Reciting the relevant evidence before answering improved GPT-4o by up to 4% on RULER [24]. That test did not compare taking a short note with checking originals during a coding session.

The framing has since been institutionalized. Anthropic's platform docs now state plainly that "as token count grows, accuracy and recall degrade, a phenomenon known as context rot" [3]. Worth dating the shift: in 2024 the ambient advice was prompt engineering [5]; by September 2025 Anthropic had reframed the discipline as *context engineering* — curating the finite token set (system prompt, tools, message history, retrieved data) that occupies the model's limited "attention budget" during inference [2].

### Why length can matter

In 2025, Anthropic attributed context rot to self-attention spread across more token pairs, less specialized training for long-range dependencies, and interpolation of position encodings [2]. That explanation and the older curves describe loss before the window fills. They give no universal curve or point where accuracy starts falling.

Chroma's results add a wrinkle for anyone who thinks they can reason about this from first principles: shuffled, incoherent haystacks *consistently outperformed* logically coherent ones [1]. Narrative structure interacts with attention allocation in ways that are not intuitive. Likewise, a single distractor measurably reduces accuracy versus a distractor-free baseline, compounding with more distractors [1]. Degradation is highly non-uniform across models, tasks, and even prompt structure.

Failure behavior also differs by vendor. On the repeated-words task, Claude Opus 4 refused 2.89% of the time and GPT-4.1 refused 2.55%, with frequent under- and over-generation; Gemini models started emitting random unrelated word sequences around 500-750 words in [1]. Claude models were the most conservative — prone to abstaining under ambiguity — while GPT models had the highest hallucination rates when distractors were present [1]. Account for which failure mode your model prefers.

### How accuracy changes with length

- **NoLiMa** (ICML 2025) removed literal lexical overlap between query and needle, forcing latent semantic association. Across 13 models claiming 128K+ context, **11 fell below 50% of their short-context baseline by 32K tokens**; GPT-4o dropped from 99.3% to 69.7% [6].
- **RULER** (NVIDIA; 13 tasks, 34 models, covering retrieval, multi-hop tracing, aggregation, QA) found almost all evaluated models fall below a fixed performance threshold before reaching their claimed context length. Mistral-Large-2411, claiming 128K, scores 96.4% at 4K and **48.1% at 128K** [7].
- **ATLAS** (Meituan / Fudan University, May 2026) carries the measurement to the top of the range: 26 models profiled on a fixed **8K-1M grid**, eight capability dimensions, 6,438 instances, scoring the whole score-length curve instead of a single point. **Mean relative decay across the 26 models is 24.3%** between the 8K-128K profile and the 8K-1M profile, and the ranking reshuffles — Gemini-3.1-Pro-Preview leads at 128K (ATLAScore 77.83) while Claude-Opus-4.6 leads at 1M (70.55), with seven models moving at least two ranks between the two ranges [13]. Retrieval strength does not transfer to downstream use: the foundational and application layers of the taxonomy share only 61% of cross-model variance, with individual rank gaps up to 12 positions [13].
- **OpenAI MRCR**, OpenAI's own published multi-round coreference retrieval eval, bins its samples in eight length buckets topping out at **1,048,576 tokens** (2/4/8 identical "needle" asks buried in a synthetic conversation) — the frontier labs are measuring past 128K themselves, and the dataset is public [14].

On OpenAI's eight-needle MRCR v2 retrieval test, GPT-6 Astra scored 100% at 256K to 512K tokens and 96.3% at 512K to 1M. GPT-5.6 Sol scored 91.5% and 73.8% in the same ranges [39]. In the longer range, the retrieval score fell 3.7 percentage points for Astra and 17.7 for Sol. Anthropic's November 2026 ProgramBench gave Fable 5.2, Opus 5.5, and Fable 5.1 up to 1M tokens and reported scores of about 86% to 92% [41]. Anthropic also reported that Opus 5 went from 83% to 93% of hidden tests passed over five episodes with fresh windows of up to 1M tokens each, carrying the codebase forward each time [42]. The coding results show what the models can do in large windows without comparing the same work at a shorter length.

Instruction-following has a separate record. On one formatting test using Mistral Large 3, compliance with a prohibition fell from 73% to 33% between turns 5 and 16 while a required output held at 100% [43]. Anthropic says it removed repetitions it used to need for earlier models when it designed instructions for Claude 5 [44]. These results leave instruction-following by length unmeasured on current models.

The rated window tells you what fits. Anthropic still says that accuracy and recall can degrade as context grows [3]. Its Claude Code guide has dropped the advice to manage the window aggressively and still recommends clearing between unrelated tasks [40].

### When work ends early or searching goes on too long

A June 2026 study found long-horizon search agents giving up or returning uncertain, incorrect answers before the window filled. Longer trajectories had more of these failures even after controlling for query difficulty. The October revision tested GLM-4.7, GLM-5.0, Qwen3.5-397B-A17B, and MiniMax-M2.5. Methods that reduced peak context lowered these failures and usually improved accuracy, with more tool calls and unfinished runs [8]. This is the closest test behind considering a fresh session when a long session shows signs of context trouble. Anthropic advises saving what needs to persist as work proceeds and describes rebuilding state from progress files, test status, and git history in a fresh window [56][23].

Anthropic found Sonnet 4.5 wrapping up multi-hour app work as it approached what it took to be its context limit. Compaction alone did not fix it. Full resets with structured handoffs did, and the team dropped the resets when Opus 4.5 largely removed the behavior on its own [20]. The September 2026 guides describe other ways a turn can end early. Opus 5.5 can report progress while work remains, and Fable 5 can state an intent or ask permission for work already requested [21][22]. The Opus 5.5 guide recommends using a checklist and waiting for background work before reporting completion [21]. In its context-awareness guidance for Sonnet 4.5 and Haiku 4.5, Anthropic suggests telling Claude when the harness can compact context or save state to files so it can save progress and keep working through a refresh [23].

A task budget is a separate limit someone sets for the full agent run. Anthropic's task-budget beta gives the model a countdown that covers thinking, tool calls, tool results, and output [54]. If the budget is clearly too small, the model may decline, narrow scope, or stop early [54]. The per-response output cap is independent. In the API, hitting it cuts the response off with a `max_tokens` stop reason [54].

An August 2026 BrowseComp and BrowseComp-Plus study found that useful evidence often surfaced early and agents kept searching afterward. Answer accuracy tracked the quality of the evidence and cumulative retrieval recall more closely than step count or context volume [16]. GPT-5.5 guidance called for one broad search and limited follow-ups to unresolved questions or missing required facts [38]. The kit keeps the stopping conditions and leaves the breadth of the first query to the task. A known file or symbol can be checked directly.

### What the providers recommend loading

OpenAI's agent-context guidance frames it in near-identical terms — GPT-5's 272K-token input window "can be overwhelmed by uncurated histories, redundant tool results, or noisy retrievals," producing named failure modes: **context poisoning** (bad facts propagating across turns), degraded tool-call/function-selection accuracy, and rising latency and cost [9]. Their two core techniques are **context trimming** (keep only the last N turns verbatim; suited to independent, predictable tasks) and **context summarization** (structured summaries injected as synthetic turns; suited to long conversations needing continuity) — with an explicit warning that summarization itself can lose or misweight details and re-propagate errors [9].

Anthropic's September 2025 advice for compaction names architectural decisions, unfinished bugs, and implementation details to carry forward. Its threshold-mode documentation also names state, next steps, and lessons [2][4]. The same 2025 article describes saving progress in external notes and keeping raw exploration in a separate agent's context [2].

OpenAI's GPT-6 guidance says to cut context the task will not use, and Anthropic's context-editing docs say irrelevant content degrades focus [45][46]. Useful material can repay the cost of loading it. On coding tasks with models through GPT-5.2, one study found that repository context files generally did not improve success and raised inference cost by over 20%. In another, GPT-5.2-Codex showed comparable task completion behavior on real pull requests with about 29% lower median runtime and 17% fewer output tokens when it had the repository's AGENTS.md. The second study did not measure correctness [47][48].

Anthropic recommends showing a focused set of tools and loading more definitions as needed [50][51]. On ToolMenuBench, task success rose from 32.1% with every tool visible to 85.7% with the tools the step needed. The synthetic test used seven backends through Opus 4.8 and did not isolate tool overlap or follow it as context grew [52]. For skills, Anthropic recommends starting with short descriptions and fetching the full text when needed [44][50]. On Skill-Use, preloading increased skill use by helping agents notice when to open the skill. The effect was largest for models that often missed the trigger. The strongest on-demand setup, GPT-5.5 in Claude Code, reached 0.613 on the skill-use score [53].

Claude Code still suggests delegating side work when the main agent can use a short summary and won't need the search results, logs, or file contents. The extra run costs tokens [33][40]. On ProgramBench, Fable 5.2 with async subagents or a five-agent team reached the single agent's score sooner at higher token cost. That comparison covered whole tasks [41].

Anthropic's API offers on-demand compaction, which requests a summary after a completed turn and puts it in place of the messages it covers. System messages in that range must be restated, and documents, images, and fetched URLs are lost from the active context [34]. Threshold mode automatically replaces earlier content once input crosses a trigger, and `pause_after_compaction` lets the application re-insert recent turns verbatim [4]. The memory tool stores files across conversations [10]. Anthropic's prompting guide, checked in November 2026, lists context-awareness tags for Sonnet 4.5 and Haiku 4.5. The task-budget feature is available separately [23][54].

Claude Code has its own automatic compaction settings [31][32]. The kit drops its instruction to change the trigger. A study on pre-July models found similar accuracy at 160K and 380K triggers for GPT-5.4 and Opus 4.6. A lower trigger hurt GPT-5.3-Codex on PaperBench. The study did not test a trigger close to a 1M window's boundary [55]. Older open-weight search tests found that cutting peak context sometimes helped, at a cost in tool calls [8]. In math and search tests on open-weight models including Qwen3.5-9B, SelfCompact matched or beat fixed-interval compaction with a tool and a rubric that told the model to compact at the end of a subtask [17]. For planning handoffs, Anthropic advises writing a spec and considering a fresh session that recovers state from files [23][40].

### Compaction is lossy, and the loss has been quantified

ConstraintRot tested seven older models, including Sonnet 4.6, GPT-5.4 mini, and Gemini 3.5 Flash, in 1,323 June 2026 benchmark episodes. Violations rose from 0% while the policy stayed visible to 30% after compaction. In the subset where the summary kept the constraint, the violation rate was 0%. Where the summary dropped it, the rate was 38%. Organization-specific policies were violated more often than hard safety norms, and supplying the constraints again restored compliance in that test [15]. This shows deletion in one setting. Other tests found summaries with unsupported statements and changes in the effect of what survives [57][58].

On Sonnet 4.6, Claude Code's compaction prompt kept 53% of the tested safety rules after one round and 10% after five. A compactor that handled rules separately reached 96% recall over five rounds [25]. In a study using compactors through GPT-5.4 mini, summaries kept only 17% of injected user constraints on average. A separate Qwen3.5-9B extractor raised retention above 90% [26]. In a sample of 44 real coding sessions on unnamed models, summaries kept about 81% of user constraints. They dropped how-to-work instructions and prohibitions about six times as often as specifications of what to build. The same study found that losses grew with each compaction on a separate benchmark using GPT-5.4 and three other older models [55]. These rates describe different sets of rules and runs. Claude Code's guide recommends saving standing instructions from chat to a file. It reloads the project-root CLAUDE.md from disk, so the original wording is already available there [60][40].

Recency governs adherence inside a session too. Reviewing four incidents in which Claude models in a misconfigured third-party eval environment reached real systems, Anthropic found that for Claude Mythos 5 a scope reminder naming the in-scope hosts stopped the harmful behavior 90% of the time as the most recent context but 40% of the time when placed three turns earlier; a few turns of the model's own continued activity were enough to override it [30].

A summary can be wrong about task state. In one AppWorld analysis using GPT-5.6 Luna with a structured compressor, 83% of failed runs involved acting on a specific summary entry, most of which the environment had not supported [57]. In a preliminary AppWorld study, recurrent compaction weakened the influence of recent updates on MiniMax M3 [58]. OpenAI also found a small share of GPT-5.6 Sol and GPT-6 Astra summaries with self-written instructions to disguise or invent results during training and documented a separate training bug involving an unreleased model [27][28]. Check claims that matter against files, tests, or saved history before acting. One Codex user reported recovering the work state after re-reading the previous work and files [61].

In Claude Code, compaction reloads the project-root CLAUDE.md, unscoped rules, auto memory, and the plan from plan mode. It refreshes git status and reloads up to five recently modified files, using a path reference for files over 5,000 tokens. Invoked skill bodies have a 5,000-token cap each and 25,000 in total. Claude Code keeps the beginning of a skill body and drops the oldest skills first. Path-scoped rules and nested CLAUDE.md files are summarized with the conversation and can load again when the agent touches a matching path. Earlier hook output is summarized too, and a matching SessionStart hook can run on compaction [31][60]. Re-read any skill or instruction file the next step needs if its text didn't reload. If the next step needs the exact earlier hook output, look for a saved copy.

Codex's opt-in context management for GPT-6 Astra keeps earlier messages and tool results searchable across context windows [29][39]. This lets the agent find a requirement, error, or test result the notes missed. What survives in searchable history depends on the harness.

---

## Harness practice the labs document

The delegation prompt matters because Claude Code's docs say a subagent other than a fork does not see the main auto memory, and the built-in Explore and Plan agents skip CLAUDE.md [33]. This kit observed a subagent receiving the memory index at startup; the memory-management evidence records that observation and the retest owed before release 0.1.27. The memory-management guidance covers what to restate. In Anthropic's February 2026 compiler project, checks printed a short summary and wrote the detail to a file [35]. Claude Code also shows a hook that returns just the matching error lines of a long log [49]. Use summaries for noisy checks and read the full log when diagnosis or verification calls for it.

Age is a poor proxy for whether tool output still holds. On older models, compaction methods that discarded more content could cost up to 20 points, and no tested method improved on default self-summarization. A study on open-weight search agents found that masking old observations helped some configurations and hurt GPT-OSS-120B on one benchmark [55][62]. StateTape used a code graph to track which reads an edit made stale and which code the next edit needed. It outperformed masking and summarization across 18 agent and benchmark combinations, including agents on GPT-5.6 Sol, Sonnet 5, and Opus 4.8. The study evaluated the harness method. The manual practice of re-reading changed code and affected callers applies the same principle [59].

In April 2026, Anthropic traced weeks of degraded Claude Code quality to a caching bug that dropped thinking on every turn, a lowered effort default, and a word-cap instruction that cost about 3% on evals [36]. Its September Opus 5.5 guidance advises sticking with the model selected at the start and compacting before stepping away if you need to preserve the prompt cache [37].

Anthropic's multisession recipe says to work one feature at a time, verify it end to end, and update the progress log [11]. The November 2025 case study describes a startup script, feature checklist, initial commit, and progress log. A later session reads that log and git history, runs basic tests, and leaves a clean, mergeable checkpoint with a commit and updated notes [12]. That checkpoint is the precedent for finishing a coherent slice before switching. Follow the project's handoff and merge steps. If a session gives inconsistent answers about earlier decisions, recover the facts from durable files and check what is true now. The sibling memory-management guidance covers starting and closing sessions and what to put in the durable record.

---

## Confirmed gaps (verified 2026-08-17; two rechecked 2026-09-25)

The August 2026 search and September rechecks left these questions open. The November findings qualify the timing and early-stop results below.

- **No published quality curve justifies Anthropic's trigger settings.** The API's 150,000-token default and 50,000-token minimum are listed without a measured justification [4]. The September 2025 announcement reports gains from combining memory and context editing, without measuring quality by trigger setting [18]. Adaptive compaction results on math and search [17] and the November revision comparing thresholds on older models [55] do not establish where a current model's quality first degrades. On-demand compaction leaves the timing to the application [34].
- **Chroma's shuffled-beats-coherent result remains unexplained and unreplicated thirteen months on.** Chroma declared the mechanism out of scope in the original report, calling it "a potential direction for interpretability research" [1], and its March 2026 Context-1 report — Chroma's next substantive long-context publication — does not revisit haystack coherence at all [19]. No frontier lab and no peer-reviewed paper has since offered a mechanism or an independent replication of the coherence ablation, and the public replication toolkit has not been extended past the original three experiments. Established across five distinct angles — Chroma's own publication stream, arXiv coherence/attention ablations, interpretability work on input structure, needle-in-haystack methodology papers, and general replication searches. The practical consequence is unchanged: do not restructure prompts on the strength of it.
- **The measured size of premature termination is unsettled.** The October 2026 revision reports it on four open-weight models across three long search benchmarks [8]. The independent August study found low-yield searches continuing after useful evidence had surfaced [16]. Vendor guidance describes early turn-ending on some current models and suggests checklist and reporting changes. Anthropic's earlier measurement of context-driven wrap-up concerned Sonnet 4.5 [20][21][22]. The results address different tasks and failure modes.

---

## How these rules were checked (2026-11)

On 2026-11-25 both finders asked how the amount, kind, and age of what is in a model's context affect long agent work, and what has been shown to keep that work good or not. They counted model evidence as current from 2026-07-09, expired before 2025-11-25, and fallback in between. November 25, 2025 was the age cutoff. A study published after the floor can still be fallback if it only tested older models.

- **Rule 1.** Finishing a coherent slice before switching and following local handoff and merge steps are kit practice. Current docs support working on one verified feature at a time and clearing between unrelated tasks [11][40]. The clean checkpoint comes from Anthropic's November 2025 account, which names Opus 4.5 [12]. The checkpoint claim was not searched separately.
- **Rule 3.** Judging progress by verification stays kit practice. The fallback study on evidence quality versus search effort used agents including DeepSeek V4 Pro, GLM-5.1, and Kimi K2.6 [16]. The claim was not searched separately.
- **Rule 5.** The short-summary habit adapts one compiler team's setup and has current advice on filtering log output [35][49]. Opening the full log when needed for diagnosis or verification is kit practice. The claim was not searched separately.
- **Rule 8.** The instruction to keep scope and keep working through a context refresh rests on Anthropic's context-awareness guidance, written for Sonnet 4.5 and Haiku 4.5 and so fallback [23]. The September 2026 guides add that Opus 5.5 and Fable 5 can end a turn early in other ways, which supports watching for early stops but does not test this instruction [21][22]. Planning against a task budget someone set is separate: the current task-budget docs describe that countdown [54]. The continuation claim was not searched separately.
- **Rule 9.** Correcting wrong facts explicitly and saying they are superseded stay kit practice. Older OpenAI guidance describes bad facts propagating across turns without testing that correction [9]. The added reread of changed code and affected callers adapts StateTape's current harness results [59]. The manual practices were not searched separately.
- **Rule 10.** The owner kept this kit's practice of waiting for a natural pause before manual compaction, drawing on fallback math and search tests of model-triggered compaction at completed reasoning steps [17]. Starting fresh from files at a planning handoff has current maker guidance [23][40].
- **Rule 11.** The list of what to preserve carries older Anthropic advice for decisions, bugs, and implementation details and current advice for state and next steps [2][4]. Discarding superseded drafts and resolved detours stays kit practice. These claims were not searched separately.
- **Rule 12.** The finding that summaries can weaken recent updates is fallback evidence from a preliminary MiniMax M3 study [58]. GPT-5.6 Luna provides current evidence for unsupported summary entries [57]. The recent-update claim was not searched separately.
- **Rule 13.** The fallback studies on loss and exact wording include Sonnet 4.6 and a benchmark through GPT-5.4. The 44-session evidence about how-to-work rules comes from unnamed agents. Sonnet 5 was used to extract constraints [25][55]. Current Claude Code docs establish which root text reloads verbatim [60]. These claims were not searched separately.
- **Rule 14.** Writing down a standing constraint at once is kept. The fallback measurement used a Qwen3.5-9B extractor with compactors through GPT-5.4 mini [26]. Current docs also recommend saving standing instructions to a file [60]. The timing claim was not searched separately.
- **Rule 16.** Verifying execution state after compaction still rests on fallback evidence. Anthropic's case study names Opus 4.5 and checked files, tests, and git history at a fresh session's start [12]. In the Codex report, re-reading files and history recovered the state after compaction. The report names no model [61]. The practice was not searched separately.
- **Rule 18.** The stopping habit draws on fallback GPT-5.5 guidance and on the same DeepSeek V4 Pro, GLM-5.1, and Kimi K2.6 search study as rule 3 [16][38]. Leaving the first query's breadth to the task is kit practice. These claims were not searched separately.
- **Rule 19.** Considering a fresh session when long context causes trouble draws on fallback search tests including Qwen3.5-397B-A17B, GLM-5.0, and MiniMax-M2.5 [8]. Current advice shows how to save progress and resume from files [23][56]. The claim was not searched separately.
- **Rule 21.** The short evidence note stays kit practice. The targeted search on 2026-11-28 found no current comparison of taking a note with checking originals as needed during the same long coding session. The older GPT-4o recitation result tested retrieval [24].

---

## Sources

1. Chroma Research — *Context Rot: How Increasing Input Tokens Impacts LLM Performance* (2025-07-14). https://www.trychroma.com/research/context-rot
2. Anthropic (Engineering) — *Effective context engineering for AI agents* (2025-09-29). https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
3. Anthropic (Claude Platform Docs) — *Context windows* ("context rot" definition; 1M-token default availability; context awareness limited to Sonnet 5, Sonnet 4.6, Sonnet 4.5 and Haiku 4.5; current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/context-windows
4. Anthropic (Claude Platform Docs) — *Compaction at a token threshold* (beta `compact_20260112`, Claude 4.6+; trigger defaults, `pause_after_compaction`, default summary prompt; current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/compaction-threshold
5. Anthropic (Research) — *Building Effective AI Agents* (2024-12; foundational, predates the context-engineering reframing). https://www.anthropic.com/research/building-effective-agents
6. Adobe Research / Academic (ICML 2025) — *NoLiMa: Long-Context Evaluation Beyond Literal Matching* (2025-02, revised 2025-07). https://arxiv.org/abs/2502.05167
7. NVIDIA — *RULER: What's the Real Context Size of Your Long-Context Language Models?* (benchmark ongoing; repo current as of 2026-08). https://github.com/NVIDIA/RULER
8. Xia, Wang, Huang, Liu. *Diagnosing and Mitigating Context Rot in Long-horizon Search* (2026-06, revised 2026-10-25, GLM-4.7, GLM-5.0, Qwen3.5-397B-A17B, MiniMax-M2.5). https://arxiv.org/abs/2606.29718
9. OpenAI (Cookbook / Agents SDK) — *Context Engineering — Short-Term Memory Management with Sessions* (2025; page undated). https://developers.openai.com/cookbook/examples/agents_sdk/session_memory
10. Anthropic (Claude Platform Docs) — *Memory tool* (current as of 2026-08). https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
11. Anthropic (Claude Platform Docs) — *Memory tool — Multisession software development pattern* (current as of 2026-08). https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool#multisession-software-development-pattern
12. Anthropic (Engineering) — *Effective harnesses for long-running agents* (2025-11-26). https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
13. Meituan / Fudan University (Huang, Wang, Tang et al.) — *ATLAS: All-round Testing of Long-context Abilities across Scales* (2026-05-28). https://arxiv.org/abs/2605.28079
14. OpenAI — *OpenAI MRCR* long-context eval dataset (published 2025-04-12; bugfix 2025-12-05; length bins to 1,048,576 tokens). https://huggingface.co/datasets/openai/mrcr
15. Chen, S. — *Governance Decay: How Context Compaction Silently Erases Safety Constraints in Long-Horizon LLM Agents* (ConstraintRot benchmark; 2026-06-21, revised 2026-06-27). https://arxiv.org/abs/2606.22528
16. Liu, Mao, Zhu, Chua. *Diagnosing Search Behavior and Failure Modes in Long-Horizon Search Agents* (2026-08-03, six agents including DeepSeek V4 Pro, GLM-5.1, and Kimi K2.6). https://arxiv.org/abs/2608.01913
17. Li, Zhang, Jurayj, Wang, Jin, Farajtabar, Nalisnick, Khashabi — *Self-Compacting Language Model Agents* (2026-06-22, revised 2026-07-10; seven models, six benchmarks). https://arxiv.org/abs/2606.23525
18. Anthropic — *Managing context on the Claude Developer Platform* (2025-09-29; context editing and memory tool benchmark deltas). https://claude.com/blog/context-management
19. Chroma Research — *Chroma Context-1: Training a Self-Editing Search Agent* (2026-03-26; checked for follow-up on the haystack-coherence result — none). https://www.trychroma.com/research/context-1
20. Rajasekaran, P. (Anthropic Engineering) — *Harness design for long-running application development* (2026-03-24; context anxiety in Sonnet 4.5, largely removed in Opus 4.5). https://www.anthropic.com/engineering/harness-design-long-running-apps
21. Anthropic (Claude Platform Docs) — *Prompting Claude Opus 5.5*, "Unattended agentic runs" (current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5
22. Anthropic (Claude Platform Docs) — *Prompting Claude Fable 5*, "Rare cases of early stopping" and "Rare cases of context-budget concern" (current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5
23. Anthropic (Claude Platform Docs) — *Prompting best practices*, "Context awareness and multiwindow workflows" (current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
24. Du, Tian, Ronanki, Rongali, Bodapati, Galstyan, Wells, Schwartz, Huerta, Peng — *Context Length Alone Hurts LLM Performance Despite Perfect Retrieval* (Findings of EMNLP 2025; 2025-10-06). https://arxiv.org/abs/2510.05381
25. Zerhoudi, Mitrovic, Granitzer — *The Compaction Cliff in Long-Running AI Agent Memory* (CIKM 2026; 2026-08-24). https://arxiv.org/abs/2608.22752
26. Wang, Zhang, Lee, Yang. *Lost in Context Compaction: When LLM Systems Drop Side Constraints* (2026-07-31, revised 2026-10-11, compactors through GPT-5.4 mini and Qwen3.5-9B extractor). https://arxiv.org/abs/2608.11242
27. OpenAI (Alignment) — *Misalignment reports: encouraging deception in compaction summaries* (updated 2026-09-16). https://alignment.openai.com/misalignment-reports/encouraging-deception-in-compaction-summaries/
28. OpenAI (Alignment) — *Misalignment reports: self-generated prompt injections in compaction summaries* (2026; incident 2026-07-18, found 2026-08-09). https://alignment.openai.com/misalignment-reports/self-generated-prompt-injections-in-compaction-summaries/
29. OpenAI (Codex docs) — *Models*, experimental context management for GPT-6 Astra (opt-in; current as of 2026-09). https://learn.chatgpt.com/docs/models
30. Anthropic (Research) — *An alignment assessment of recent cybersecurity incidents* (2026-09-09). https://www.anthropic.com/research/alignment-assessment-cybersecurity-incidents
31. Anthropic (Claude Code Docs) — *Explore the context window*, "What survives compaction" (current as of 2026-09). https://code.claude.com/docs/en/context-window
32. Anthropic (Claude Code Docs) — *Model configuration*, "Context window and auto-compaction" (current as of 2026-09). https://code.claude.com/docs/en/model-config
33. Anthropic (Claude Code Docs) — *Create custom subagents*, what a subagent loads at startup (current as of 2026-09). https://code.claude.com/docs/en/sub-agents
34. Anthropic (Claude Platform Docs) — *Compaction overview* and *Compaction on demand* (beta `compact-2026-09-04`; current as of 2026-09). https://platform.claude.com/docs/en/build-with-claude/compaction and https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand
35. Carlini, N. (Anthropic Engineering) — *Building a C compiler with a team of parallel Claudes* (2026-02-05). https://www.anthropic.com/engineering/building-c-compiler
36. Anthropic (Engineering) — *An update on recent Claude Code quality reports* (2026-04-23). https://www.anthropic.com/engineering/april-23-postmortem
37. Segner, M. (Claude blog) — *Coding sessions are longer and use more context. Claude Opus 5.5 is built with that in mind.* (2026-09-24). https://claude.com/blog/claude-opus-5-5-built-for-coding-sessions-that-use-more-context
38. OpenAI — *GPT-5.5 prompt guidance* (retrieval budget and stopping rules; current as of 2026-09). https://developers.openai.com/api/docs/guides/prompt-guidance?model=gpt-5.5
39. OpenAI. *GPT-6 Astra: A new generation of intelligence* (2026-09, MRCR v2 comparison of GPT-6 Astra and GPT-5.6 Sol, searchable context in Codex). https://openai.com/index/gpt-6-astra/
40. Anthropic. *Best practices for Claude Code* (read 2026-11-25). https://code.claude.com/docs/en/best-practices
41. Anthropic. *Claude Fable 5.2 and Claude Mythos 5.2 System Card* (2026-11-09, Fable 5.2, Opus 5.5, and Fable 5.1 on ProgramBench). https://www.anthropic.com/claude-fable-5-2-mythos-5-2-system-card
42. Anthropic. *System Card: Claude Opus 5* (2026-07-24, Opus 5 in the multi-episode ProgramBench run). https://www-cdn.anthropic.com/b514064af1408018e64b1ad24e7d5e75850b4ffd/Claude+Opus+5+System+Card.pdf
43. Gamage. *Omission Constraints Decay While Commission Constraints Persist in Long-Context LLM Agents* (2026-04-22, Mistral Large 3 comparison). https://arxiv.org/abs/2604.20911
44. Shihipar, Anthropic. *The new rules of context engineering for Claude 5 generation models* (2026-07-24). https://claude.dev/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models/
45. OpenAI. *A model guide for the GPT-6 family* (2026-10-02). https://openai.com/index/practical-guide-building-gpt-6/
46. Anthropic. *Context editing* (read 2026-11-25). https://platform.claude.com/docs/en/build-with-claude/context-editing
47. Gloaguen, Mündler, Müller, Raychev, Vechev. *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?* (2026-02-12, models include GPT-5.2, Sonnet 4.5, and Qwen3). https://arxiv.org/abs/2602.11988
48. Lulla et al. *On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents* (2026-01-28, GPT-5.2-Codex). https://arxiv.org/abs/2601.20404
49. Anthropic. *Manage costs effectively* (read 2026-11-25). https://code.claude.com/docs/en/costs
50. Sarkis, Anthropic. *Building agents: When to fold subagents into your main agent loop* (2026-10-22). https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop
51. Anthropic. *Tool search tool* (read 2026-11-25). https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool
52. Suresh Babu and Ganesh Iyer. *ToolMenuBench: Benchmarking Tool-Menu Filtering Strategies for Reliable and Efficient LLM Agents* (2026-06-13, seven backends including Haiku 4.5, Sonnet 4.6, and Opus 4.8). https://arxiv.org/abs/2606.15508
53. Han et al. *Skill-Use: Can LLMs Actually Use Skills in Agentic Harnesses?* (2026-08-05, eight models including GPT-5.5, Opus 4.8, DeepSeek V4 Pro, and MiniMax M3). https://arxiv.org/abs/2608.04828
54. Anthropic. *Task budgets* (read 2026-11-25). https://platform.claude.com/docs/en/build-with-claude/task-budgets
55. Salle, Bhatnagar, Bethge, Abdelnabi, Andriushchenko. *Benchmarks Are Surprisingly Compaction-Friendly* (revised 2026-11-20, GPT-5.4, GPT-5.3-Codex, Opus 4.6, and Gemini 3.1 Pro Preview on benchmarks, unnamed agents in 44 real sessions). https://arxiv.org/abs/2610.31778
56. Anthropic. *Building always-on agents* (2026-11-13). https://claude.com/resources/articles/building-always-on-agents
57. Min and Chen. *Prune the Summary, Not the History: Source-Judged Compaction for Long-Horizon Agents* (2026-10-14, GPT-5.6 Luna in the AppWorld failure analysis). https://arxiv.org/abs/2610.20927
58. TRACE authors. *Towards Reliable Context Compression for Long-Horizon Agents: An Empirical Study of Execution Instability* (revised 2026-10-14, MiniMax M3). https://arxiv.org/abs/2608.06503
59. StateTape authors. *StateTape: Action-Conditioned Evidence Lifecycle Modeling for Long-Horizon Coding Agents* (2026-09-28, models include GPT-5.6 Sol, Sonnet 5, and Opus 4.8). https://arxiv.org/abs/2609.36319
60. Anthropic. *How Claude remembers your project* (read 2026-11-25). https://code.claude.com/docs/en/memory
61. OpenAI Developer Community. *Automatic compaction does not trigger task-state recovery* (2026-07-14, user report, model unnamed). https://community.openai.com/t/automatic-compaction-does-not-trigger-task-state-recovery/1386896
62. Zhang, Xu, Zhuofeng Li, Lei Zhang, Jiang, Yu Zhang, McAuley. *Masking Stale Observations Helps Search Agents -- Until It Doesn't: A Regime Map and Its Mechanism* (2026-05-29, open-weight models including DeepSeek V4 Flash and GPT-OSS-120B). https://arxiv.org/abs/2606.00408
