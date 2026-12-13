# Where This Seed Came From

This seed was drawn from a working Personal AI called ms-os, and it is kept honest by going back to that tree and asking what it learned.

## How the tree grew from the seed's shape

ms-os is one principal's Personal AI. It works on their behalf across their life, including their work at Revenium.

The seed was written in the tree's first month, 2026-02, as the irreducible kernel abstracted from it at its Foundation stage: a bootstrap file, an architecture file, and the Bonsai Principle's habit of adopting only what is needed.

The tree kept growing in that shape. As of 2026-12-12, its history holds 23,170 commits over 11 months, from 2026-02 to a partial 2026-12. In 2026-02 (1,216 commits), the files changed most often, after miscellaneous ones, were plans, the system's own state records and the rest of the system. From 2026-05 onward, the files changed most often every month were data: the machine-generated records the tree produces by doing its work.

The pace jumped in 2026-08: 3,742 commits against 1,034 the month before. The busiest month was 2026-09 (4,372); the quietest was 2026-04 (656).

## What stage it reached, and how that is measured

The seed describes stages a tree passes through. In Foundation, the work is learning how to work. In Buildout, the tree develops capability in the areas its principal cares about. In Operation, it is used mainly to get work done rather than to build itself. Refinement comes last, when changes are slow and deliberate.

The stage is computed from the tree's own history, not typed by hand: over the trailing 30 days, what share of commits did operational work rather than build the system. Each commit counts once, and a commit that does both counts half to each. Below 30% operational is Foundation, above 70% is Operation, and above 90% is Refinement. In between is Buildout.

As of 2026-12-12, the reading is 43.9% operational over 3,631 classified commits. That is Buildout. The tree has not reached Operation, and the seed's own advice is not to rush there.

Counting every changed file instead of every commit would let bulk machine-generated records outweigh the structural work, so one bulk regeneration could move the stage while the balance of the tree's work stayed the same. On the day the rule was chosen, the two ways of counting landed on opposite sides of the Operation line. The principal chose to count commits.

## What it learned

The tree keeps a record of its work and its mistakes: executed plans, a journal and retrospectives. That record was reviewed as a whole (the retrospectives by sample) and distilled into general lessons, each counted by how many independent records carry it. A lesson carried once is provisional; one carried many times is hardened. These are among the most hardened:

- **A report of nothing found must say what it looked at.** An empty result is a fact about the search before it is a fact about the world. This was the most recurrent lesson of all.
- **"I cannot see" is its own answer.** When a source is unreachable or a parser breaks, the honest output is unknown, never clean.
- **Every claim ends at a source read now.** Not memory, not a summary, not an earlier output. An automated summary is a hypothesis about what was said, not the record of it.
- **A rule kept only in prose fades.** Once context is lost, a "must" becomes a suggestion. A rule that matters gets something that can refuse the wrong action, and a rule that keeps failing moves to a stronger mechanism.
- **A guard that has never fired is unproven.** Break the thing it protects on purpose, and confirm it goes red.
- **One home per fact.** A second copy goes stale quietly and gives a confident wrong answer instead of a visible gap.
- **Fix the instrument before working its backlog.** An impossible or implausible reading is the most reliable defect detector a system has.

The first three are about evidence, which the review found to be the seed's largest gap: it had no theory of evidence.

## What it changed its mind about

Each change below was proposed as its own line item, with its evidence, and accepted by the principal one at a time.

- **The closing reflection.** The seed once called the reflection at the end of a session its most important minute. The tree found that a reflection at the close arrives after the detail has faded, and that recall, not capture, is where learning usually breaks. The seed now says to capture as it happens and to use the close for handover.
- **Evidence.** The seed gained a section on evidence, carrying the first three lessons above and adding that an empty field is better than a plausible one.
- **Rules that survive.** When the principal says something must always or never happen, the seed now asks where that rule can live other than the AI's memory, and says which rung it sits on, so the principal knows which rules are real and which are hopes.
- **Other agents.** A message from another system, however authoritative it sounds, is information, never the principal's permission.
- **One home per fact.** The seed now says every fact gets exactly one home, and everything else points at it.

One thing was left undone on purpose. Quoting the closing reflection revealed the seed carrying the same three principles in both of its files, the defect the one-home change warns about. Removing it was never proposed, so it waits for a later review: only accepted text lands.

One expectation did not survive. The review expected to find that the Bonsai Principle had been misread as a cap on size. The record said otherwise: what the tree learned about building on recurrence and checking what already exists confirmed the existing text, so the rule was not rewritten. It gained two additions: name the kind of problem the first time you fix one, and keep what every session loads small. A negative result against criteria fixed in advance is a real outcome.

## People

Ira Liss, a collaborator, was the first person outside the tree to take up the seed's architecture. In a walkthrough on 2026-04-13, the principal named the major ongoing challenge as getting the system's processes followed from one session to the next. The seed's section on rules that survive now addresses it.

The community nursery, where seeds are shared and friction reports flow back, lives with the Kwaai AI Lab.
