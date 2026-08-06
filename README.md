# Milestone Adjudicator

An Intelligent Contract on GenLayer that evaluates whether a grant or bounty milestone deliverable meets specified criteria using decentralized AI consensus.

## Contract Address

| Network | Address | Explorer |
|---------|---------|----------|
| Studio | `0x50C4282c44E631ada2a8dC6B3FF1f14D33095f4d` | [View on Explorer](https://explorer-studio.genlayer.com/address/0x50C4282c44E631ada2a8dC6B3FF1f14D33095f4d) |

## Purpose

Grant providers, bounty platforms, and DAOs need a way to verify that milestone deliverables actually meet the agreed-upon criteria. Today this is done manually — slow, expensive, and not scalable. The Milestone Adjudicator replaces that process with an on-chain, AI-consensus-backed evaluation primitive that any protocol or application can use.

## How It Works

### State

The contract manages three primary entities:

- **Milestones** — created by the sponsor (the party funding the work). Each milestone has a description, evaluation criteria, an evidence URL, and a reward amount.
- **Submissions** — the submitter (the party doing the work) provides an evidence URL and a brief summary demonstrating that the milestone is complete.
- **Evaluations** — the core AI consensus result. Each evaluation stores the decision, confidence, which criteria were met/unmet, and the full reasoning.

### Consensus Flow

When `evaluate_milestone` is called, GenLayer's **Equivalence Principle** kicks in:

1. **Leader** fetches the evidence URL and sends both the evidence and criteria to an LLM, asking it to return a structured evaluation (`decision`, `confidence`, `criteria_met`, `criteria_unmet`, `reasoning`).
2. **Validators** independently fetch the same evidence URL and repeat the evaluation.
3. **Decision matching** — validators compare:
   - The `decision` field (`pass` / `partial` / `fail`) must match exactly between leader and validator.
   - The `confidence` must be within 15 points.
   - The `criteria_met`/`criteria_unmet` lists must be logically consistent with the decision.
4. If a majority of validators accept, the leader's evaluation is stored on-chain and the milestone status is updated. If consensus fails, the transaction is **undetermined** — state is not modified.

### Why This Design Is Secure

- **Validators re-fetch evidence independently** — they do not trust the leader's fetched data. Each validator makes its own web request and runs its own LLM evaluation.
- **Decision, not prose, is what matters** — two valid LLMs will word their reasoning differently. The contract only requires agreement on the objective decision and confidence fields.
- **Logical consistency checks** — a "pass" decision with more unmet than met criteria is rejected, preventing LLM hallucination from producing inconsistent outputs.
- **Role-based access** — only the sponsor can create milestones, ensuring no one can retroactively change the rules.

## Contract API

### Write Methods

| Method | Parameters | Description |
|--------|-----------|-------------|
| `create_milestone` | `milestone_id: str`, `description: str`, `criteria: str`, `evidence_url: str`, `reward: u256` | Create a new milestone (sponsor only) |
| `submit_evidence` | `milestone_id: str`, `evidence_url: str`, `summary: str` | Submit evidence for a pending milestone (sponsor only, once per milestone, no replacement) |
| `evaluate_milestone` | `milestone_id: str` | Trigger AI consensus evaluation; terminal — cannot be called twice |
| `reevaluate_milestone` | `milestone_id: str` | Sponsor-only authorized reevaluation; resets status to pending and clears previous evaluation |

### View Methods

| Method | Parameters | Returns |
|--------|-----------|---------|
| `milestone_count` | — | Total number of milestones |
| `get_milestone_status` | `milestone_id: str` | Current status: `pending`, `approved`, `partial`, or `rejected` |
| `get_milestone_reward` | `milestone_id: str` | Reward amount for the milestone |

## Setup

### Prerequisites

- Python 3.10+
- pip

### Milestone Adjudicator

```bash
# Install dependencies
cd milestone-adjudicator
pip install -r requirements.txt

# Run direct-mode tests (fast, no server needed)
pytest tests/direct/ -v

# Run integration tests against local Studio
genlayer up
pytest tests/integration/ -v -s
```

### Content Quality Assessor

```bash
# Install dependencies
cd content-quality-assessor
pip install -r requirements.txt

# Run direct-mode tests (fast, no server needed)
pytest tests/direct/ -v

# Run integration tests against local Studio
genlayer up
pytest tests/integration/ -v -s
```

## Key Patterns Demonstrated

- **Equivalence Principle** with `run_nondet_unsafe` and custom leader/validator functions
- **Partial field matching** — objective fields (decision, confidence) are compared programmatically; subjective fields (reasoning) are not
- **Source-grounded validation** — validators re-fetch the same evidence and independently evaluate, rather than trusting the leader's output
- **Logical consistency checks** — decision must be consistent with the criteria_met/criteria_unmet lists
- **Role-based access control** — sponsor-only milestone creation

---

## Content Quality Assessor

A companion contract that evaluates content quality and originality using decentralized AI consensus with comparison source retrieval for plagiarism detection.

See [Content Quality Assessor README](content-quality-assessor/README.md) for full documentation.

### Contract Address

| Network | Address | Explorer |
|---------|---------|----------|
| Studio | `0x5BF72e91c567c4db7fF2690dA3EB16eaFbe55Cbb` | [View on Explorer](https://explorer-studio.genlayer.com/address/0x5BF72e91c567c4db7fF2690dA3EB16eaFbe55Cbb) |
- **JSON output format** — `response_format="json"` ensures parseable LLM responses
- **Stable field extraction** — only stable decision fields are compared, avoiding consensus failures from timestamps or non-deterministic data
