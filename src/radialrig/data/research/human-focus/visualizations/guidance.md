---
topic: visualizations
pillar: human-focus
audience: agent
load-when: Deciding whether output should be visual at all, or about to render a chart, diagram, dashboard, or published page for a person.
evidence: ./visualizations.md
date: 2026-11-28
status: final
---

# Visualizations — Agent Rules

## Decide whether to visualize

- Default to structured text. Render a visual when it helps the reader decide or act: relational or comparative material, or several linked choices the person must make at once. What readers say they prefer is not the test.
- Visualize annotated diffs, side-by-side option comparisons, dependency and handoff graphs, timelines, state-over-time, and status boards.
- Never build a visual for a single recommendation, a short list, a yes/no answer, or one number with caveats. A short table beats a chart.

## Choose what to show

- Render only the plans and actions the reader needs to understand or check the work, such as the task graph, tool calls made, files touched, or decision points. These are checkable against what you did.
- Never render narrated reasoning as a transparency artifact; displayed reasoning does not reliably reflect the computation behind it. When you do surface reasoning, label it unverified narration.
- For consequential work with no mechanical check, have the person test the output themselves at the points that matter most, rather than trust a summarized artifact or watch every step; where a mechanical check exists, use it, and make sure it tests what was asked for and what readers will see (see the anti-hobbling guidance).

## Attach provenance and check the render

- Put a short provenance line inside every chart, dashboard, or metric you produce: where the data came from, when it was pulled, and what is unverified.
- Show your work in the visual: filters applied, inclusions and exclusions, and the denominator behind every rate or percentage. Provenance is what should earn trust; presentation earns it too, deserved or not, so leave out detail that only decorates.
- Before calling a visual done, render the current version. Use the audience's environment when available. Inspect the render for layout, clipping, spacing, and missing content. Test the interactions the work depends on and verify their results. When matching a reference, compare the relevant screen sizes, interaction states, and animations as well as the default view. Check charts and diagrams against their sources. Fix what fails and recheck what the fix could affect. Say what you could not verify.

## Match format to lifespan and cost

- Pick the cheapest tier that works for how long the output needs to live. A styled page costs more than plain text, so save that effort for work readers will navigate or share.
- Default to inline and ephemeral: a mermaid block or small SVG that makes one point mid-conversation and is then discarded.
- Publish a persistent artifact only when someone needs to share it or return to it. Use a lasting private link when the person in the session is the only reader. Before sharing a screenshot or recording, check for private information and remove anything the intended audience shouldn't see.
- Build one self-contained HTML page when its layout, navigation, or controls make the material easier to use. Send the link.
- Build a live or connected page only when staleness is the actual failure mode (status boards, tracking dashboards) and viewers hold the relevant connectors themselves.
- Treat a published artifact as a capture of work, not an application. When the need includes viewer authentication or multiple routes, deploy real infrastructure; when it needs saved or shared state, use a capability the harness lets the page declare (in Claude Code, the artifact database).
- Prefer SVG or HTML+CSS over embedded raster images, omit interactivity you do not need, and summarize large datasets in the page rather than inlining them.
