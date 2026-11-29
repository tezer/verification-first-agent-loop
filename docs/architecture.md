# Proposed setup: a verification-first agent loop for product owners, on open-weight models

This is how I would set up a loop where product owners (POs), most of them not programmers,
turn requirements into acceptance checks and ship merged pull requests (PRs) with agents.
It is a proposal. The small demo in this repo proves parts of it. I say below which parts.

## Rules the design follows

1. The definition of done is written and frozen before any code. Agents cannot edit it.
2. The agent that gives the verdict did not write the code and runs on another model family.
3. A failed, skipped or missing check blocks merge.
4. The harness decides, not a model. A model's "looks good" is input, never the verdict.
5. Every model call is logged with tokens and cost, by model and role.
6. Every loop has an attempt limit, a budget limit and a stall stop.
7. Trust opens in stages. A stage opens only while reverts stay under an agreed limit.

## Components

```mermaid
flowchart LR
  subgraph PO["Product owner workspace"]
    SPEC["Spec + definition of done"]
    CHK["Acceptance checks (visible + hidden)"]
    FMAP["Feature map"]
  end

  subgraph CTX["Shared context (git)"]
    LOCK["Lock file (hash of spec + checks)"]
    VSKILL["Verification skills"]
    STATE["Loop state + memory"]
  end

  subgraph LOOP["Loop runner"]
    ORCH["Orchestrator (limits, stall stop, budget stop)"]
    WRITER["Writer agents (OpenMausBot / OpenCode)"]
    VERIFIER["Verifier agent (other model family)"]
  end

  subgraph MODELS["Model serving on rented or owned GPUs"]
    GW["OpenAI-compatible gateway (vLLM / SGLang / llama.cpp)"]
    FA["Family A: code models"]
    FB["Family B: verifier models"]
  end

  subgraph CI["Forge + CI"]
    LOCKGATE["Lock gate"]
    RUNNER["Check runner (sandbox, no network)"]
    MERGE["Merge gate"]
  end

  PROMPT["Prompt generation and critique (Claude / GPT, offline only)"]
  LEDGER["Ledger: tokens and cost by model and role"]
  TRUST["Trust controller: stage limits, revert rate"]

  SPEC --> LOCK
  CHK --> LOCK
  FMAP --> VSKILL
  LOCK --> LOCKGATE
  ORCH --> WRITER
  ORCH --> VERIFIER
  WRITER --> GW
  VERIFIER --> GW
  GW --> FA
  GW --> FB
  GW --> LEDGER
  WRITER -->|"PR"| LOCKGATE
  LOCKGATE --> RUNNER
  RUNNER -->|"evidence"| VERIFIER
  VERIFIER -->|"audit"| MERGE
  RUNNER --> MERGE
  TRUST --> MERGE
  MERGE -->|"merged or reverted"| TRUST
  STATE <--> ORCH
  VSKILL --> RUNNER
  PROMPT -.->|"prompts and skills, reviewed by a person"| VSKILL
  PROMPT -.-> ORCH
```

Notes:

- **Claude and GPT stay outside the loop.** They help write and criticise prompts and skills.
  No PR is written or judged by them.
- **Shared context lives in git**, next to the code: specs, definitions of done, feature maps,
  verification skills, loop state. A second person continues a loop by reading it, with no new brief.
- **The check runner is the only place checks run.** Agents cannot edit the checks, and the lock gate
  proves it on every run.

## One loop, from spec to merged PR

```mermaid
sequenceDiagram
  autonumber
  actor PO as Product owner
  participant CTX as Shared context (git)
  participant ORCH as Orchestrator
  participant W as Writer (family A)
  participant CI as CI: lock gate + check runner
  participant V as Verifier (family B)
  participant MG as Merge gate
  participant L as Ledger

  PO->>CTX: Spec, definition of done, acceptance checks
  PO->>CTX: Freeze (lock file)
  ORCH->>CI: Verify lock
  ORCH->>V: Canary: show a planted defect
  V-->>ORCH: Audit
  Note over ORCH,V: The verifier must reject the planted defect every time, or the run is blocked

  loop Until merged, or a stop fires
    ORCH->>W: Spec + visible checks + last rejection
    W-->>ORCH: Code (PR)
    W->>L: Tokens, cost, role
    ORCH->>CI: Run visible and hidden checks in the sandbox
    CI-->>ORCH: Evidence (ran, passed, failed)
    alt A check failed, was skipped, or is missing
      ORCH->>W: Rejection (hidden checks stay hidden)
    else All checks passed
      ORCH->>V: Spec + code + evidence
      V-->>ORCH: Rule-by-rule audit with quoted code
      V->>L: Tokens, cost, role
      ORCH->>MG: Checks + audit (quotes verified by the harness)
      alt Every rule ok and every quote is in the file
        MG-->>PO: Merged, with verification artifacts
      else Audit failed
        ORCH->>W: Rejection with the rule numbers
      end
    end
  end

  Note over ORCH: Stops: attempt limit, token budget, same failure 3 times
  MG->>L: Cost per merged PR, failed attempts included
```

## What the demo in this repo already proves, and what it does not

| Part | In the demo | Not in the demo |
|---|---|---|
| Open-weight models on a GPU, measured | Yes: two model families, tokens per second, ledger | Rented GPUs, vLLM or SGLang, larger models |
| Locked checks, hidden checks, blocked merge | Yes | Running in a real CI system |
| Verifier on another family, planted defect | Yes: 0 of 5 rejected before my fix, 21 of 23 after | A verifier that never misses |
| Stall, budget and attempt stops | Yes | |
| OpenMausBot runs the loop | Yes | OpenCode and LM Studio Bionic wired in |
| Shared context for several people | No | All of it |
| Staged trust toward thousands of PRs a month | No | All of it |
| POs writing their own checks | No | All of it. This is the main work. |

## Coaching product owners

The loop is the easy part. The hard part is that a PO who does not program must write a check
that a machine can run and that an agent cannot talk its way past.

1. **One page first.** A PO guide with one worked example: a requirement, the same requirement as
   three acceptance checks, and one check that looks right but lets a bug through.
2. **Checks before code, always.** The PO writes the checks, a second person reads them, they are frozen.
3. **Plant a failure.** Each PO plants one defect and watches the loop reject it. This teaches more than slides.
4. **Read evidence, not code.** The PO learns to read the check output and the audit, and to ask
   "which rule does no check cover?"
5. **Ship alone.** A PO is done when they have shipped one PR with their own checks, their own loop
   and one planted failure rejected.

## pstack: what I would keep, change and drop here

I have read the pstack skill files and run its bug-fix workflow on this repo. I have not used it on a large codebase.

**Keep**

- *Prove it works.* Verify against the real artifact, not a proxy.
- *A verification skill and a feature map per product*, refreshed often. This is what lets an agent
  check its own work, and it is the shared context a second person needs.
- *Failing repro first in git history, then the fix.* It is the cheapest audit trail there is.
- *Small verifiable units.* Each PR ends in a check.
- *Independent review* by a model that did not write the code.
- *Evidence in every reply and every PR*: the decisive failing and passing output.

**Change**

- *Model routing.* pstack assumes several strong hosted models and panels of them. On open-weight
  models the roles must be fewer and cheaper, and the routing must follow measured cost per merged PR.
- *Who owns the test.* In pstack the agent may write the failing test. For POs the acceptance checks
  are written by a person, frozen, and locked before any code.
- *Who decides.* Small verifiers miss. In my runs a 12B verifier accepted a planted defect in 2 of 23
  audits even after my fix. So the harness decides, the verifier must quote code, and a canary runs first.
- *The entry point.* A non-programmer should start from a spec template and a check builder,
  not from a free-text command.
- *Limits.* Attempt, budget and stall stops are explicit and enforced by the harness.

**Drop, at least at the start**

- *Arena and swarm* (many parallel attempts) and *multi-model panels*. They trade tokens for quality.
  That trade only works when tokens are close to free. Bring them back per task if the ledger says they pay.
- *Unattended autopilot.* It comes back stage by stage, as the revert rate allows.
- *Skills tied to one editor or one language* that the teams here do not use.

## Quality gates I use today

My daily setup, on hosted models, for my own products:

1. Problem brainstorm with a "CEO" agent.
2. Technical decomposition and top-level plan with a "CTO" agent.
3. A "lead developer" agent turns the specification into a development plan, split into PRs and issues.
   I review and approve the plan.
4. One lead agent plans, manages and supervises the implementation. It does not write code.
5. Several subagents write the code. Smaller models take the small tasks.
6. Every PR goes through a loop: lint, tests, and an external code review by a different model
   (Codex or Copilot), for several rounds, until the reviewers find no critical or important problem
   in the core functionality. Smaller findings become GitHub issues.
7. After deployment, integration and end-to-end tests run as UI scenarios.

The merge gate for step 6 is open source: [rloop](https://github.com/tezer/rloop).
It re-derives the merge decision on every call, treats a missing signal as a blocker, and binds the
reviewer's verdict to the exact commit it was given on.

**One real example from this repo.** My first verifier was asked for a verdict and answered "accept"
to a planted defect 5 times out of 5 (`runs/run-1`, `runs/run-1b` to `run-1e`). The gate that caught
this was the canary. The fix: the verifier audits each spec rule and quotes the code, and the harness
checks the quotes and decides. After the fix it rejected the defect 21 times out of 23. See the README.
