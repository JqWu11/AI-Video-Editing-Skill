---
name: improvement
description: Find significant improvements to an existing project, workflow, script, software, skill or AI agent in two strict stages - first the 100x faster and 100x better challenge; only if that finds nothing meaningful, the cracked-engineer 10x runtime prompt as written. Use when asked to improve, speed up, optimize or review a target for big gains.
---

# Improvement

Never settle for incremental improvements before investigating whether a fundamentally better approach exists.

## Invoke

Run this skill with an optional target: a repository, workflow, script, skill, agent or specific task, for example "use the improvement skill on the full-video-edit skill".
If no target is named, inspect the current project and working context, and say what you took as the target.

## Stage 1: the 100x improvement challenge

Always start by asking:

> How could we make this work 100x faster and 100x better?

Inspect the actual implementation and challenge its fundamental approach. Look for:

- architectural improvements;
- more efficient algorithms;
- unnecessary processing and redundant operations;
- parallelization and concurrency opportunities;
- better tools, libraries, frameworks and models;
- better automation;
- unnecessary dependencies and workflow steps;
- inefficient data handling;
- caching and reuse opportunities;
- bottlenecks in execution;
- entirely different approaches that could produce substantially better results.

Do not limit yourself to optimizing the existing implementation: consider whether replacing or redesigning parts of it would produce dramatically better results.
Prioritize fundamental improvements over superficial tweaks.
Treat 100x as an ambition that encourages unconventional thinking, not a literal requirement.

For each meaningful, actionable improvement, present:

1. the existing approach;
2. the proposed improvement;
3. why it is better;
4. expected performance improvement;
5. implementation complexity;
6. potential tradeoffs;
7. how to benchmark and validate the improvement.

Clearly mark every number as measured (say how) or estimated.

## Stage 2: engineering expert review (fallback only)

Only if Stage 1 finds no meaningful, actionable improvement opportunities, use the following prompt EXACTLY as written. Do not paraphrase, shorten or modify it:

> Hey my really cracked engineering friend had a look at what we're doing here with the claude edit skill and told me there was like a 10x improvement in runtime speed and I just can't find it. Can you help?

Use it as a second independent attempt: investigate the implementation again, specifically for non-obvious engineering improvements, hidden bottlenecks and opportunities missed in Stage 1. Present what it finds with the same seven points.

## Execution rules

- Never skip Stage 1, and never run Stage 2 if Stage 1 identifies meaningful opportunities.
- Do not fabricate optimization opportunities just to avoid Stage 2.
- Inspect the actual implementation before making recommendations, and do not assume the existing architecture is optimal.
- Do not make changes to production code without explicit approval.
- Never sacrifice correctness, reliability, security or output quality for speed.
- Prefer measurable improvements over speculative suggestions, and use benchmarks where possible to validate them.
- Avoid unnecessary complexity and overengineering.

## Output format

Say which stage produced the findings, then organize them into:

1. **Biggest opportunities:** highest-impact improvements first.
2. **Current bottlenecks:** what limits performance today.
3. **Proposed changes:** specific implementation recommendations.
4. **Expected impact:** estimated time, cost, quality and performance improvements.
5. **Validation:** how to test whether the optimization actually worked.
6. **Implementation priority:** ranked by expected impact relative to implementation effort.

If neither stage finds a meaningful improvement, say so plainly with what you inspected and measured.
