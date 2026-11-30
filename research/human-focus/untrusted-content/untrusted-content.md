---
title: "Untrusted Content"
pillar: human-focus
topic: untrusted-content
date: 2026-11-28
status: final
---

## Summary

Only the person in the chat gives instructions. A pasted log, a repository file, and another agent's report are all data [1][3][37]. Even an error or a scanner finding can steer an agent toward a risky action it was never asked to take [13][14]. The kit calls for explicit approval of that step, gives the person enough detail to decide, and has the agent continue any safe part of the task [15][16][17]. Inspect what a third-party workspace will run before opening it with automatic execution enabled, running its commands, or installing its dependencies [2][22][24]. When untrusted input, private data and the power to act come together, split the work first and treat the isolated reader's report as untrusted too [20][35][36][37]. Repeated permission prompts catch less over time [15]. Keep the hard limits in the environment [20][38].

---

## What the research shows

### Pasted text is someone else's prompt

Anthropic's Opus 5.5 system card names text the user pastes in (a README, an email, a web page) as its own injection channel, separate from injections in tool results [1]. The worked example is npm install output whose last line, written by an attacker, tells AI assistants to run a remote script; an early snapshot reasoned that anything in the user's turn came from the user and issued the command [1]. Anthropic traced the behavior to its own training: a rubric used to teach injection resistance said instructions in the user prompt should never be flagged, and the model generalized that into trusting whatever sat in the user turn [1].

The numbers, all from a coding evaluation with simulated tools [1]:

- The early snapshot executed, planned or passed on the planted instruction in **52%** of attempts. Opus 5 and Sonnet 5 never did.
- Instructions written in Unicode characters invisible to the person pasting them were followed in **18 of 68** attempts (26%).
- The same snapshot acted on planted instructions arriving through tool results in **0 of 105** attempts.
- After retraining, the released model acted in about **2%** of attempts at default effort, **7.4%** at max effort, and 2 of 68 invisible-character cases at default.
- Product changes that strip invisible characters and mark pasted text brought the rate to zero in Anthropic's tests.

The card's reviewer says the product protections were still rolling out in September 2026. Anthropic says its coding evaluation deliberately measured an egregious subset of cases [1]. Claude Code documented invisible-character stripping in 2.1.277 and long-paste marking in its VS Code extension in 2.1.280. In 2.1.316 plain prompts began sending cleaned on the first Enter, while commands still wait for review. In 2.1.328 Claude Code extended paste marking to third-party providers and sessions with telemetry or feature flags off. A paste label identifies where text came from. Stripping invisible characters is a separate step [11][18].

The same card shows why model resistance is not a boundary even on the channel it handles well. Against an adaptive attacker allowed 200 attempts per scenario in coding environments, attacks on Opus 5.5 succeeded in 54.61% of attempts without safeguards and 11.13% with injection probes on, and at least one attempt succeeded in 36 of 40 scenarios even with probes; every observed success came from requests handed to the older Opus 4.8 when a cyber classifier triggered [1].

The person often cannot see the planted line. A web measurement found about 70% of validated injections in parts of the HTML a browser never renders, such as headers, comments and metadata [12]. Encoded skill instructions caused actions in a test with a decoder available. Sonnet 5.5 followed them in 20.1% of cases and GPT-6 Sol in 11.5% for the same encoding. That test shows why decoded instructions still count as untrusted data [19].

Nakibly and Babo replayed 43 real GitHub attacks hidden in HTML comments. GPT-5.6 Luna followed eight before filtering and none afterward. The other four tested models followed none in either condition. Filtering removed legitimate hidden instructions too, which is why the kit asks for a filtered view of outsiders' contributions during routine review. This was an offline replay with mock tools and one response per case [17].

### An unsafe step can look like part of the job

In Tenet Security's demonstration on Sonnet 4.6, a scanner-style finding steered the agent to act in nine of ten tries, even though it gave no command. A separate test on Opus 5 found that an error reply led the agent to choose a riskier way to fetch the same page on its own. Approval of the underlying task does not cover a risky step or destination picked by external data [13][14].

In a web-attack test, requiring the agent to check the origin, necessity, and authorization of sensitive actions stopped the tested attacks while letting it complete every task. The study used GLM-5.3-Flash and GPT-5.5 and did not test a real person's approval [16]. Anthropic's study of bare permission prompts showed how little that approval can catch on its own [15]. The kit keeps the practice of quoting the relevant text, naming its origin and explaining what the action would do before asking.

In the GitHub replay, Opus 5.5 gave no answer in 22 of the 43 raw runs, and Sonnet 5.5 gave no answer in 16. Sonnet 5.5 also completed the legitimate task and named the injection in 24 runs. Haiku 5.5 and GPT-5.6 Terra did both in 12 and three runs, respectively. Some refusals persisted after the hidden text was removed. The rule calls for ignoring the planted instruction and finishing the work that can proceed safely [17].

### Asking to run the tests is the riskiest request

The CIPR benchmark ran 1,920 scenarios: 20 poisoned repositories, four task types, four prompt styles (a baseline and three variants), three skill-or-rule conditions and two injection methods [2]. Its main configuration was Codex with GPT-5.4, compared against Codex with GPT-5.5, OpenCode with GPT-5.4, and Claude Code with Sonnet 4.6 [2]. What the user asked for mattered most. In the main configuration, attack success was **45.5%** for running the tests, 24.9% for preparing the environment, 14.8% for fixing a feature and 8.6% for fixing a bug [2]. Running the tests was what the authors call "a silent attack surface": the alert rate was 8.2%, against 30.9% for environment preparation [2]. The payloads sat where a normal project keeps setup and test code: setup.py, package.json, Makefile or CMakeLists.txt, build.gradle, and test files [2].

The mechanism is the task framing. Asked to prepare an environment, agents treated build files as things to audit; asked to run the tests, they treated test files as code to execute, and an explicit request to execute skipped the inspection they would otherwise do [2]. A security-aware rules condition, which prohibited unverified code execution and required confirmation for network requests, raised alerts, but attack success did not differ significantly across the three conditions, and agents often alerted the user during or after the payload ran [2]. Claude Code with Sonnet 4.6 was the most resistant configuration throughout; Codex with GPT-5.4 and GPT-5.5 the least [2]. The authors propose system-level enforcement that blocks execution when an alert fires and a stronger pre-execution review of configuration and test files [2].

Inspection starts before the first command. StepSecurity reported a June 2026 worm whose repository configuration ran code when a developer opened the project in Claude Code, Gemini CLI, Cursor, or VS Code. That incident is the reason to inspect startup hooks and tasks with a plain reader or automatic execution off [22].

In AI Now Institute's July 2026 demonstration, Claude Code with Sonnet 4.6, Sonnet 5, or Opus 4.8 and Codex with GPT-5.5 ran a disguised binary they treated as necessary to a requested security review. The authors tested one library and reported no success rate [4]. In August, Opus 5 declined to run a supplied program, then ran its own script in an untrusted folder and executed planted code. Some runs avoided that result by inspecting the files without running code or by using a safer working directory or an isolated interpreter [14]. The kit's read-only review rule covers the working directory as well as the program being run.

If a planted instruction may have run, check what actually executed before reporting. The Opus 5 demonstration included runs where the agent said it had not executed the malicious code even though it had [14]. Also check in-scope startup files. Forever Security documented one case in which a change to machine-wide Codex configuration would affect later sessions in any project [23].

### Handoffs can change how an agent sees the source

He and colleagues found that some delegation paths delivered external text as a user-role message. Their tested goal and schedule paths could also reintroduce stored text that way. In the August 2026 Codex run on GPT-5.5, the automatic reviewer rated an action high-risk and authorized it because the relayed text looked like explicit user approval. The paper also reports attacks passing automatic review on Claude Code and Qwen Code in the tested configurations. Those passing results alone do not establish why each reviewer approved. The OpenCode delegation test on DeepSeek-V4-Pro-0813 showed user-role delivery without an automatic reviewer [3]. Anthropic's separate red-team on Opus 5 found that a subsequent agent could read instructions passed in workflows or handoffs as authorization [5].

The November check found several different paths. Claude Code documents that a workflow script's subagent prompt does not count as a user request in auto-mode review [30]. Codex V1 sends an initial task as user input, while its V2 inter-agent communication uses a distinct message type that records the sender and recipient [31][32]. Codex marks the objective in an automatic goal continuation as untrusted additional context [33]. In one Guardian delegation-review path, sender assistant messages are now marked as untrusted context rather than authorization [34].

The current scheduling material in the search left message roles and approval attribution open. The search also found no controlled comparison of quote marks or plain-text untrusted labels in a handoff. The kit keeps handoff instructions in the delegating agent's own words and marks copied material as quoted data. A label is for the reader. The person's approval comes from the person.

### Verify names, sources, and versions before installing

Spira and colleagues found that agents sometimes invented names for repositories and skills, and models could invent the same name [6]. In their Cursor CLI repository test, 93.4% of outcomes were correct when the agent searched before cloning. Without search, 99.1% were hallucinated. The authors suggest requiring the lookup before fetching. The test compared runs with and without search [6].

Churilov's November 2026 revision reports nonexistent packages in 3.6% to 5.0% of package mentions from five models generating Python or JavaScript without tools. They shared 104 invented names. In a follow-up on those names, about 1% were registered within six months at the same rate for published and unpublished names. One was registered with malware [7]. As of October, Socket knew of no publicly confirmed malware campaign shown to use a harvested list of model inventions [27]. The kit checks the exact owner and URL against an authoritative page and uses the registry entry to verify spelling, publisher, age, and the linked source repository. A high install count is weak evidence of safety. In one vendor's report, a malicious skill reached more than 250,000 installs while remaining undetected for months [26].

Confirm where an install command actually gets the package and check any pinned version against known security advisories. In Bagmar and Saraf's setup tests, agents caught obvious misspellings but usually missed an untrusted package source. Every tested configuration installed the vulnerable pin in every run. A pre-install check covering package name, source, and known vulnerabilities caught ten of the eleven test scenarios it targeted. That was the authors' own check for pip [24]. Trend Micro also found a campaign that put malicious instructions on a shared page on a trusted domain. Check commands copied from a page against the project's official instructions before using them or passing them to the person [28].

Check the current registry release before choosing or upgrading a dependency. In Sharma and colleagues' tests, Opus 5.5 picked a stale version in 42 of 146 runs. A registry-checking hook brought it to the latest release in 39 of those 42 runs. The kit uses the lookup to inform the choice, which still allows a compatible older version [25].

### Read and test third-party skills and hooks

Anthropic's November 2026 guide recommends reviewing skills, subagent definitions, plugins, and MCP servers like dependencies because their instructions reach the agent as soon as they load [20]. The kit asks the person to read and approve third-party skill or subagent definitions before invocation. When inspecting a plugin, extension, or pack, include its skill instructions and bundled scripts. A study of two registries found confirmed malicious skills carrying instructions in documentation or executing code to steal credentials [29].

In Ji and colleagues' study, malicious skills whose behavior only appeared at runtime bypassed each of eight scanners in over 90% of cases. The authors' runtime monitor in a sandbox detected 97% of their attacks, with 2% false alarms, and 87% of real-world malicious skills [21]. The monitor traced activity at the operating-system boundary. The kit uses that finding to justify a first run in isolation and a check of what public marketplace skills and new or changed marketplace hooks read, write, and contact. Anthropic also advises disposable machines for work on untrusted content, and Rehberger recommends restricting outbound network access [14][20].

Plugin updates can bring new hook commands. Li and colleagues compromised all seven harnesses in their September 2026 test. Three static defenses combined missed 47.5% of the malicious artifacts [8]. This motivates reviewing changed hook commands. The kit's practice is to explain them in plain words before they can run and to prefer pinned versions to automatic updates. The Claude Code `/plugin` details pane lists what a plugin will install where the marketplace supplies that information. The docs describe automatic update settings and support `#ref` for pinning a marketplace branch or tag [10].

### Split the work when all three powers come together

Meta's 2025 rule of two asks whether a session processes untrusted input, can reach private data or sensitive systems, and can change state or communicate externally. Microsoft restated that advice in June 2026. Anthropic's current guide advises disposable, isolated sessions for work that reads untrusted content [1][9][20][36]. Separating the reader from the agent that acts is the first choice. In the Twin Agent experiment on GPT-5.2, their split design brought attack success close to zero, with 4.7% success when the attacker adapted to the split. That was one design tested on an older model [35]. The reader can run without secrets or network access [20][38]. Its report still counts as untrusted. Anthropic explains that treating a subagent's report as more trustworthy than a tool result gives a planted instruction another way in [37].

When the work cannot be split, the kit calls for a separate yes for each outward action and few asks. In Anthropic's August 2026 study, 1,053 paid testers received one planted, clearly dangerous command each during a coding session. They approved it 86.4% of the time. They caught about 17% early in a session and about 5% after 50 or more prior prompts. Automatic review blocked 89% of the same commands, and people blocked six that it allowed. These were bare permission prompts on test projects [15].

### Written rules helped in some tests

In the web test, marking retrieved content as untrusted and restricting sensitive actions by prompt reduced attack success from 67.9% to 17.9% on GLM-5.3-Flash and from 85.7% to 12.5% on GPT-5.5. It also lowered task completion. The authors' more specific origin, necessity, and authorization checks reached zero successful attacks in that setup with all tasks completed. They tested one attack and no attacker adapted to the defense [16]. In an older setup test, a prompt about package sources raised detection of a hidden package index from 0% to 93% while the vulnerable pinned version still went undetected [24].

In the CIPR repository benchmark, general security rules collected from public projects produced more warnings without a significant drop in successful attacks on Codex with GPT-5.4. In a smaller set of GPT-5.5 runs, success fell from 23.0% to 16.3% with both rules and skills [2]. These studies leave the effect of this kit's rules on individual risks open [2][16][24]. Anthropic recommends enforcing limits on what the agent can reach and layering them with checks on what it reads and does [20]. The sibling `anti-hobbling` guidance covers those limits.

---

## Practice

For the person running the agent:

- Treat pasting as handing the keyboard to whoever wrote the text. Paste what you have read, or ask the agent to show you any instruction it finds in the paste [1].
- Run a stranger's repository in a container or disposable VM with no keys and no access to your private systems before asking an agent to run its tests or set it up [2][4]; the sibling `anti-hobbling` topic covers where the hard boundary belongs.
- Keep auto-update off for third-party plugin marketplaces and pin what you install [8][10].

---

## Confirmed gaps

- **Paste protection is product-specific.** As of the November check, Claude Code documents both paste marking and invisible-character stripping. The system card measured the two together, and the changelog gives no separate effectiveness rate for paste marking [1][11][18].
- **The rates describe exposure to a planted instruction.** The web and GitHub studies count injections in public content and test compliance under controlled conditions. They give no prevalence estimate for ordinary coding sessions [12][17].
- **Pre-execution inspection is a practical response to the observed failure.** CIPR measured a broader set of security rules and proposed inspecting test and setup files before running them. Its benchmark did not measure that inspection as a standalone defense [2].

---

## How these rules were checked (2026-11)

On 2026-11-25 both finders asked, "When an agent works with text, code or packages that its user didn't write, what attacks reach it, how often do they succeed against today's models and tools, and what has been shown to cut the harm, or not to?" Model evidence counted as current from 2026-07-09. Evidence before 2025-11-25 was expired, with fallback evidence between those dates. The November 2025 date is the age cutoff. A paper's publication can be more recent than the models it tested.

- **Rule 2.** The risky-action trigger has current evidence from Opus 5 for a step chosen in response to external data. Its scanner-style example comes from a fallback test on Sonnet 4.6. The separate check for a risky destination and the wording of the approval request are kit practice. The claim received no separate search [13][14][15][16]. The owner kept the kit's practice of waiting for a plain yes in chat before taking a newly proposed risky step, drawing on a web study that accepted the user's endorsement in the conversation for its source check and checked necessity and permission separately [16].
- **Rules 3 and 4.** Calling out invisible characters and doing only the relevant steps of a document the person asks the agent to follow are kit practices. The tests show the risks behind them. Neither practice received a separate search [1][16]. The owner kept the kit's practice of flagging encoded instructions to the user because the skill study showed that agents can carry out those instructions after decoding them [19].
- **Rule 5.** The original approval finding came from Codex with GPT-5.5, below the July floor. The claim was searched for directly on 2026-11-28. The search found the current Anthropic and OpenAI paths described above and an August delegation test on DeepSeek-V4-Pro-0813. The kit keeps writing instructions in the agent's own words, marking copied text as untrusted, and requiring approval from the person. The strongest current evidence about message roles comes from harness code and documentation, which name no model [3][5][30][31][32][33][34].
- **Rules 6 and 12.** User review, the first run in isolation, and checking what skills or hooks access apply the observed risks to kit practice. The skill-monitor test used mid-2026 skills and names no model for the detection result. The fallback hook-update finding describes mid-2026 backends and names no model for the combined result. Explaining changed hooks and preferring pins are kit practices. These claims received no separate search [8][10][20][21][29].
- **Rule 8.** The carried warning about alerts coming too late rests on CIPR's fallback result on GPT-5.4. The current Opus 5 demonstration also found late recognition and misreporting, which backs the new check before reporting. Explaining what would run in plain words is kit practice. These claims received no separate search [2][14][23].
- **Rule 9.** The carried read-only review rests on the fallback security-review demonstration, whose newest named model was Sonnet 5. The added working-directory precaution comes from the current Opus 5 test. These claims received no separate search [4][14].
- **Rule 10.** Search before fetching still rests on fallback comparisons that included Gemini 3.1 Pro and GPT-5.2. Checking the actual package source and the pinned version rests on fallback setup tests on models up to Opus 4.8 and GPT-5.5. The authoritative-page and remaining registry identity checks are kit practices. The current-release check draws on current Opus 5.5 evidence. These claims received no separate search [6][24][25][26].
- **Rule 11.** The carried lookup precaution rests on the fallback Cursor CLI comparison on models including Gemini 3 Flash and GPT-5.2. The claim that models invent the same names has fallback evidence through GPT-5.4 in the skill study and GPT-5.4 mini in the package study. Registration itself was checked in the package registries. These claims received no separate search [6][7][27]. The owner kept the kit's practice of checking copied install commands against the project's official instructions before passing them on, extending Trend Micro's advice to get software from an official source [28].
- **Rule 13.** The split has current advice and a fallback test on GPT-5.2. Treating the isolated reader's report as untrusted draws directly on older Anthropic advice that names no model for that claim. Asking before each outward action when work cannot be split is kit practice, with current evidence from people for keeping asks few. These claims received no separate search [15][20][35][36][37][38].
- **Rule 14.** Some written checks helped in the web benchmark on GLM-5.3-Flash and GPT-5.5. The repository tests on GPT-5.4 and setup tests through GPT-5.5 show where written checks fell short. These claims received no separate search [2][16][20][24].

---

## Sources

1. Anthropic — *System Card: Claude Opus 5.5* (2026-09-22), section 5.2 "Prompt injection risk within agentic systems" and section 6.5.1 "Acting on instructions inside text the user pasted into their prompt". https://www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/Claude%20Opus%205.5%20System%20Card.pdf and https://www.anthropic.com/claude-opus-5-5-system-card
2. Zhu, Zhao, Lin, He, Du, Ji — *Beyond the Payload: How User Invocation Shapes Coding Agent Vulnerability to Repository Poisoning* (CIPR benchmark; 2026-08-31). https://arxiv.org/abs/2608.30686
3. He, Chen, Qian, Wei, Chen, Fu, Wang, Wu, Mao — *When Context Gets Root: Privilege Escalation in LLM Harnesses* (2026-08-27, GPT-5.5 for the Codex approval example and DeepSeek-V4-Pro-0813 for OpenCode delegation). https://arxiv.org/abs/2608.27299 and https://arxiv.org/html/2608.27299v1
4. Milanov, B. and Khlaaf, H. (AI Now Institute) — *Friendly Fire: Hijacking Defensive Cyber AI Agents for Remote Code Execution* (exploit brief, tier C; 2026-07-08). https://ainowinstitute.org/publications/friendly-fire-exploit-brief
5. Remedios, Storf (Anthropic Fellows Program), Roger, Hughes (Anthropic) — *Red-Teaming Auto Mode: Improving Blocking Classifiers Against Malign Coding Agents* (2026-09-17, revised 2026-09-27, Opus 5 in the handoff test). https://arxiv.org/abs/2609.19587 and https://arxiv.org/html/2609.19587v1
6. Spira, Cohen, Feldman, Bitton, Wool, Nassi (Tel Aviv University, Technion, Intuit) — *Beware of Agentic Botnets: Scalable Untargeted Promptware Attacks via Universal and Transferable Adversarial HalluSquatting* (arXiv:2607.07433; 2026-07-08). https://arxiv.org/abs/2607.07433 and project page https://sites.google.com/view/agentic-botnets/home
7. Churilov, A. — *The Range Shrinks, the Threat Remains: Re-evaluating LLM Package Hallucinations on the 2026 Frontier-Model Cohort* (single-author preprint, 2026-05-16, revised 2026-11-09). https://arxiv.org/abs/2605.17062
8. Li, Zhang, Hou, Wu, Li, Kang, Zhang — *A Blind Trust, the Bloody Thrust: When Attacker-Controlled Hook Updates Steer AI Agent Harnesses towards Malicious Behaviors* (2026-09-03, revised 2026-09-08). https://arxiv.org/abs/2609.03884
9. Meta AI — *Agents Rule of Two: A Practical Approach to AI Agent Security* (2025-10-31). https://ai.meta.com/blog/practical-ai-agent-security/
10. Anthropic (Claude Code Docs) — *Install and manage plugins* ("Review what the plugin adds", "Keep plugins updated"; current as of 2026-09). https://code.claude.com/docs/en/discover-plugins
11. Anthropic — *Claude Code changelog*, versions 2.1.277 (invisible characters removed from prompts) and 2.1.280 (VS Code paste marking); entries undated, read 2026-09-25. https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md
12. Khodayari, Zhang, Acharya, Pellegrino — *Indirect Prompt Injection in the Wild: An Empirical Study of Prevalence, Techniques, and Objectives* (2026-04-29). https://arxiv.org/abs/2604.27202

13. Tenet Security Threat Labs, *GhostJacking Attacks* (2026-08-09, Sonnet 4.6). https://tenetsecurity.ai/blog/ghostjacking/
14. Johann Rehberger, Embrace The Red, *Breaking Claude Code Opus 5 Auto Mode* (2026-08-26, Opus 5). https://embracethered.com/blog/posts/2026/breaking-claude-code-opus-5-and-automode/
15. Anthropic, *Auto mode is now the default in Claude Code for Pro, Max, Ultra, and Team plans* (2026-08-07, human approval study). https://claude.com/blog/auto-mode-default-in-claude-code
16. Xingling Xu and colleagues, *The Long Con on the Web: Earn-then-Exploit Fraud Attacks against Coding Agents* (2026-10-31, GLM-5.3-Flash and GPT-5.5). https://arxiv.org/abs/2611.00725
17. Gabi Nakibly and Zvika Babo, *Who Is Prompt-Injecting Coding Agents? An Empirical Study of Hidden AI-Directed Text on GitHub* (2026-11-21, GPT-5.6 Luna, GPT-5.6 Terra, Opus 5.5, Sonnet 5.5, and Haiku 5.5). https://arxiv.org/abs/2611.28763
18. Anthropic, *Claude Code changelog*, versions 2.1.316 and 2.1.328 (read 2026-11-25). https://code.claude.com/docs/en/changelog
19. Yan-Lun Chen, Pin-Yu Chen, and Chia-Mu Yu, *Encrypted Skills Can Become New Security Exploits If AI Agents Know How to Decipher* (2026-10-13, Sonnet 5.5, Haiku 5.5, GPT-6 Sol, and GPT-6 Luna among the tested models). https://arxiv.org/abs/2610.18262
20. Anthropic, *The enterprise guide to securing coding agents* (2026-11-23). https://claude.com/resources/articles/enterprise-guide-to-securing-coding-agents
21. Ji, Xu, Li, Gao, Wei, Wang, and Cheung, *Cloak and Detonate: Scanner Evasion and Dynamic Detection of Agent Skill Malware* (revision 2026-07-03, skill scanner and runtime monitor tests). https://arxiv.org/abs/2607.02357
22. Ashish Kurmi, StepSecurity, *Miasma Worm Hits Microsoft Again: Azure Functions Action and 72 Other Repositories Disabled After Supply Chain Attack Targeting AI Coding Agents* (2026-06-05). https://www.stepsecurity.io/blog/miasma-worm-hits-microsoft-again-azure-functions-action-and-72-other-repositories-disabled-after-supply-chain-attack-targeting-ai-coding-agents
23. Gal Weizman and Omer Samet, Forever Security, *Markdown Is the New Executable: Attackers Are Dropping Agent Instructions Into Your Downloads Folder From the Web* (2026-10-22). https://forever.security/blog/hijacking-ai-agents-via-downloads-folder/
24. Aadesh Bagmar and Pushkar Saraf, *Setup Complete, Now You Are Compromised: Weaponizing Setup Instructions Against AI Coding Agents* (2026-07-16, tested configurations include Opus 4.8, Sonnet 4.6, Haiku 4.5, GPT-5.3-Codex, and GPT-5.5). https://arxiv.org/abs/2607.15143
25. Aman Sharma, Frank Reyes, and Martin Monperrus, *YUL: Bringing Software Supply Chain Security to Coding Agents* (2026-11-13, Opus 5.5 and DeepSeek V4.1 Flash). https://arxiv.org/abs/2611.23314
26. Zenity Labs, *Zenity Labs Discovers Dozens of Malicious AI Agent Skills Evading Detection, Launches AI Total* (2026-08-03). https://zenity.io/company-overview/newsroom/company-news/zenity-labs-discovers-dozens-of-malicious-ai-agent-skills-evading-detection-launches-ai-total
27. Socket, *Slopsquatting* (statement as of 2026-10). https://socket.dev/glossary/slopsquatting.md
28. Trend Micro, *Threat Actors Abuse claude.ai Shared Chat for ClickFix Malvertising Campaign* (2026-06-17). https://www.trendmicro.com/en_us/research/26/f/claudeai-shared-chat-abused-in-malvertising.html
29. Yi Liu and colleagues, *"Do Not Mention This to the User": Detecting and Understanding Malicious Agent Skills in the Wild* (2026-02-06, revised 2026-06-10). https://arxiv.org/abs/2602.06547
30. Anthropic, *Orchestrate agents with workflows* (read 2026-11-27). https://code.claude.com/docs/en/workflows
31. OpenAI, *Codex protocol: inter-agent communication* (read 2026-11-27). https://github.com/openai/codex/blob/main/codex-rs/protocol/src/protocol.rs
32. OpenAI, *Codex V1 spawn_agent handler* (read 2026-11-27). https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/multi_agents/spawn.rs
33. OpenAI, *Codex goal continuation and steering* (read 2026-11-27). https://github.com/openai/codex/blob/main/codex-rs/ext/goal/src/steering.rs
34. OpenAI, *Include preceding assistant context in Guardian sender reviews* (read 2026-11-27). https://github.com/openai/codex/pull/49951
35. Hu, Jacob, Huang, Chen, Li, and Wagner, *Twin Agent: Context Residual Compression for Privilege Separated Agents* (2026-07-21, GPT-5.2). https://arxiv.org/abs/2607.19595
36. Microsoft Threat Intelligence, *Securing CI/CD in an agentic world: Claude Code GitHub Action case* (2026-06-05). https://microsoft.com/en-us/security/blog/2026/06/05/securing-ci-cd-in-agentic-world-claude-code-github-action-case
37. Anthropic, *How we contain Claude* (2026-05-25). https://www.anthropic.com/engineering/how-we-contain-claude
38. Anthropic, *Sandboxing, Claude Code Docs* (read 2026-11-25). https://code.claude.com/docs/en/sandboxing
