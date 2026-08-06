# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *


@allow_storage
class MilestoneData:
    description: str
    criteria: str
    evidence_url: str
    reward: u256
    status: str

    def __init__(self, description: str, criteria: str, evidence_url: str, reward: u256):
        self.description = description
        self.criteria = criteria
        self.evidence_url = evidence_url
        self.reward = reward
        self.status = "pending"


@allow_storage
class SubmissionData:
    milestone_id: str
    submitter: Address
    evidence_url: str
    summary: str
    status: str

    def __init__(self, milestone_id: str, submitter: Address, evidence_url: str, summary: str):
        self.milestone_id = milestone_id
        self.submitter = submitter
        self.evidence_url = evidence_url
        self.summary = summary
        self.status = "submitted"


@allow_storage
class EvaluationData:
    milestone_id: str
    decision: str
    confidence: u256
    criteria_met: DynArray[str]
    criteria_unmet: DynArray[str]
    reasoning: str
    evaluated_by: Address

    def __init__(
        self,
        milestone_id: str,
        decision: str,
        confidence: u256,
        criteria_met: DynArray[str],
        criteria_unmet: DynArray[str],
        reasoning: str,
        evaluated_by: Address,
    ):
        self.milestone_id = milestone_id
        self.decision = decision
        self.confidence = confidence
        self.criteria_met = criteria_met
        self.criteria_unmet = criteria_unmet
        self.reasoning = reasoning
        self.evaluated_by = evaluated_by


class MilestoneAdjudicator(gl.Contract):
    sponsor: Address
    milestones: TreeMap[str, MilestoneData]
    submissions: TreeMap[str, SubmissionData]
    evaluations: TreeMap[str, EvaluationData]

    def __init__(self):
        self.sponsor = gl.message.sender_address

    @gl.public.view
    def milestone_count(self) -> i32:
        return len(self.milestones)

    @gl.public.view
    def get_milestone_status(self, milestone_id: str) -> str:
        ms = self.milestones.get(milestone_id)
        if ms is None:
            return ""
        return ms.status

    @gl.public.view
    def get_milestone_reward(self, milestone_id: str) -> u256:
        ms = self.milestones.get(milestone_id)
        if ms is None:
            return 0
        return ms.reward

    @gl.public.write
    def create_milestone(
        self,
        milestone_id: str,
        description: str,
        criteria: str,
        evidence_url: str,
        reward: u256,
    ) -> None:
        assert gl.message.sender_address == self.sponsor, "Only sponsor can create milestones"
        assert milestone_id not in self.milestones, "Milestone already exists"
        assert len(description.strip()) > 0, "Description cannot be empty"
        assert len(criteria.strip()) > 0, "Criteria cannot be empty"
        assert len(evidence_url.strip()) > 0, "Evidence URL cannot be empty"

        self.milestones[milestone_id] = MilestoneData(
            description, criteria, evidence_url, reward
        )

    @gl.public.write
    def submit_evidence(self, milestone_id: str, evidence_url: str, summary: str) -> None:
        assert gl.message.sender_address == self.sponsor, "Only sponsor can submit evidence"
        assert milestone_id in self.milestones, "Milestone does not exist"
        ms = self.milestones[milestone_id]
        assert ms.status == "pending", "Milestone is not pending"
        assert milestone_id not in self.submissions, "Evidence already submitted for this milestone"

        self.submissions[milestone_id] = SubmissionData(
            milestone_id, gl.message.sender_address, evidence_url, summary
        )

    @gl.public.write
    def evaluate_milestone(self, milestone_id: str) -> dict:
        assert milestone_id in self.milestones, "Milestone does not exist"
        assert milestone_id in self.submissions, "No submission found for this milestone"
        assert milestone_id not in self.evaluations, "Milestone already evaluated"

        sub = self.submissions[milestone_id]
        ms = self.milestones[milestone_id]
        evidence_url = sub.evidence_url
        criteria = ms.criteria
        description = ms.description

        def leader_fn() -> dict:
            response = gl.nondet.web.get(evidence_url)
            evidence_text = response.body.decode("utf-8")

            prompt = f"""
You are an evaluator for a grant/bounty milestone. Based on the evidence provided,
determine whether the deliverable meets the specified criteria.

Milestone Description: {description}
Criteria: {criteria}

Evidence content:
{evidence_text}

Evaluate the evidence and return JSON with the following fields:
{{
    "decision": "pass" | "partial" | "fail",
    "confidence": 0-100,
    "criteria_met": list of strings describing which criteria were met,
    "criteria_unmet": list of strings describing which criteria were not met,
    "reasoning": "your detailed reasoning explaining the decision"
}}

Decision rules:
- "pass" means all major criteria are clearly satisfied by the evidence
- "partial" means some criteria are met but not all
- "fail" means the evidence does not support that criteria were met

Respond only with valid JSON, no markdown formatting, no extra text.
"""

            result = gl.nondet.exec_prompt(prompt, response_format="json")
            return result

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False

            leader_data = leader_result.calldata

            if not isinstance(leader_data, dict):
                return False

            if "decision" not in leader_data:
                return False

            if leader_data["decision"] not in ("pass", "partial", "fail"):
                return False

            if not isinstance(leader_data.get("confidence"), (int, float)):
                return False

            if not (0 <= leader_data["confidence"] <= 100):
                return False

            if not isinstance(leader_data.get("criteria_met"), list):
                return False

            if not isinstance(leader_data.get("criteria_unmet"), list):
                return False

            if not isinstance(leader_data.get("reasoning"), str):
                return False

            validator_result = leader_fn()

            # Compare the decision and confidence.
            # Reasoning text will differ between nodes and is not compared.
            decision_match = (
                leader_data["decision"] == validator_result["decision"]
                and abs(leader_data["confidence"] - validator_result["confidence"]) <= 15
            )

            if not decision_match:
                return False

            # Cross-check: at least one of criteria_met or criteria_unmet must be non-empty
            if not leader_data["criteria_met"] and not leader_data["criteria_unmet"]:
                return False

            # Decision must be consistent with the criteria lists
            if (
                leader_data["decision"] == "pass"
                and len(leader_data["criteria_unmet"]) > 0
            ):
                if (
                    len(leader_data["criteria_unmet"])
                    > len(leader_data["criteria_met"])
                ):
                    return False
            elif leader_data["decision"] == "fail":
                if (
                    len(leader_data["criteria_met"]) > 0
                    and len(leader_data["criteria_unmet"]) == 0
                ):
                    return False

            return True

        result = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)

        # Validate returned values before writing to storage
        assert result["decision"] in ("pass", "partial", "fail"), "Invalid decision value"
        assert isinstance(result["confidence"], (int, float)), "Confidence must be numeric"
        assert 0 <= result["confidence"] <= 100, "Confidence out of range"
        assert isinstance(result["criteria_met"], list), "criteria_met must be a list"
        assert isinstance(result["criteria_unmet"], list), "criteria_unmet must be a list"
        assert isinstance(result["reasoning"], str), "reasoning must be a string"
        assert len(result["reasoning"]) > 0, "reasoning cannot be empty"

        eval_data = EvaluationData(
            milestone_id,
            result["decision"],
            u256(result["confidence"]),
            result["criteria_met"],
            result["criteria_unmet"],
            result["reasoning"],
            gl.message.sender_address,
        )
        self.evaluations[milestone_id] = eval_data

        ms = self.milestones[milestone_id]
        if result["decision"] == "pass":
            ms.status = "approved"
        elif result["decision"] == "partial":
            ms.status = "partial"
        else:
            ms.status = "rejected"

        return result

    @gl.public.write
    def reevaluate_milestone(self, milestone_id: str) -> dict:
        assert gl.message.sender_address == self.sponsor, "Only sponsor can reevaluate"
        assert milestone_id in self.milestones, "Milestone does not exist"
        assert milestone_id in self.submissions, "No submission found for this milestone"
        assert milestone_id in self.evaluations, "Milestone has not been evaluated yet"

        ms = self.milestones[milestone_id]
        ms.status = "pending"

        del self.evaluations[milestone_id]

        return self.evaluate_milestone(milestone_id)
