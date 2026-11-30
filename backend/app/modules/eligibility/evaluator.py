from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union


@dataclass
class CriteriaEvaluationTrace:
    field: str
    operator: str
    expected_value: Any
    actual_value: Any
    is_satisfied: bool
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field": self.field,
            "operator": self.operator,
            "expected_value": self.expected_value,
            "actual_value": self.actual_value,
            "is_satisfied": self.is_satisfied,
            "explanation": self.explanation,
        }


@dataclass
class EvaluationResult:
    is_eligible: bool
    traces: List[CriteriaEvaluationTrace] = field(default_factory=list)
    failing_reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_eligible": self.is_eligible,
            "failing_reasons": self.failing_reasons,
            "criteria_breakdown": [t.to_dict() for t in self.traces],
        }


class ASTEligibilityEvaluator:
    # Safe, sandboxed declarative rule AST evaluator.
    SUPPORTED_OPERATORS = {
        "gte", ">=",
        "gt", ">",
        "lte", "<=",
        "lt", "<",
        "eq", "==",
        "neq", "!=",
        "in",
        "not_in",
        "contains_any",
        "contains_all",
        "between",
    }

    @staticmethod
    def _evaluate_leaf(node: Dict[str, Any], context: Dict[str, Any]) -> Tuple_Result:
        field_name = node.get("field", "")
        op = str(node.get("operator", "eq")).lower()
        expected = node.get("value")

        actual = context.get(field_name)
        is_satisfied = False
        explanation = ""

        # Normalize floats if numeric comparison
        actual_num = None
        expected_num = None
        if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
            actual_num = float(actual)
            expected_num = float(expected)

        if op in ["gte", ">="]:
            if actual_num is not None and expected_num is not None:
                is_satisfied = actual_num >= expected_num
            explanation = f"{field_name} ({actual}) >= {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op in ["gt", ">"]:
            if actual_num is not None and expected_num is not None:
                is_satisfied = actual_num > expected_num
            explanation = f"{field_name} ({actual}) > {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op in ["lte", "<="]:
            if actual_num is not None and expected_num is not None:
                is_satisfied = actual_num <= expected_num
            explanation = f"{field_name} ({actual}) <= {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op in ["lt", "<"]:
            if actual_num is not None and expected_num is not None:
                is_satisfied = actual_num < expected_num
            explanation = f"{field_name} ({actual}) < {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op in ["eq", "=="]:
            if isinstance(actual, str) and isinstance(expected, str):
                is_satisfied = actual.strip().upper() == expected.strip().upper()
            else:
                is_satisfied = actual == expected
            explanation = f"{field_name} ({actual}) == {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op in ["neq", "!="]:
            if isinstance(actual, str) and isinstance(expected, str):
                is_satisfied = actual.strip().upper() != expected.strip().upper()
            else:
                is_satisfied = actual != expected
            explanation = f"{field_name} ({actual}) != {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op == "in":
            if isinstance(expected, (list, tuple, set)):
                expected_set = {str(x).strip().upper() for x in expected}
                is_satisfied = str(actual).strip().upper() in expected_set
            explanation = f"{field_name} ({actual}) in {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op == "not_in":
            if isinstance(expected, (list, tuple, set)):
                expected_set = {str(x).strip().upper() for x in expected}
                is_satisfied = str(actual).strip().upper() not in expected_set
            explanation = f"{field_name} ({actual}) not in {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op == "contains_any":
            student_skills = {str(s).strip().upper() for s in (actual or [])}
            required_skills = {str(s).strip().upper() for s in (expected or [])}
            common = student_skills.intersection(required_skills)
            is_satisfied = len(common) > 0
            explanation = f"{field_name} contains any of {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op == "contains_all":
            student_skills = {str(s).strip().upper() for s in (actual or [])}
            required_skills = {str(s).strip().upper() for s in (expected or [])}
            is_satisfied = required_skills.issubset(student_skills)
            explanation = f"{field_name} contains all of {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        elif op == "between":
            if actual_num is not None and isinstance(expected, (list, tuple)) and len(expected) == 2:
                is_satisfied = float(expected[0]) <= actual_num <= float(expected[1])
            explanation = f"{field_name} ({actual}) between {expected} ({'PASS' if is_satisfied else 'FAIL'})"

        else:
            explanation = f"Unknown operator '{op}' (FAIL)"

        trace = CriteriaEvaluationTrace(
            field=field_name,
            operator=op,
            expected_value=expected,
            actual_value=actual,
            is_satisfied=is_satisfied,
            explanation=explanation,
        )
        return is_satisfied, [trace]

    @classmethod
    def evaluate(cls, node: Dict[str, Any], context: Dict[str, Any]) -> EvaluationResult:
        if not node:
            # Empty rule implies universal eligibility
            return EvaluationResult(is_eligible=True, traces=[])

        node_type = str(node.get("type", "")).upper()

        if node_type == "AND":
            conditions = node.get("conditions", [])
            all_traces = []
            all_satisfied = True
            failing_reasons = []

            for cond in conditions:
                res = cls.evaluate(cond, context)
                all_traces.extend(res.traces)
                if not res.is_eligible:
                    all_satisfied = False
                    failing_reasons.extend(res.failing_reasons)

            return EvaluationResult(
                is_eligible=all_satisfied,
                traces=all_traces,
                failing_reasons=failing_reasons,
            )

        elif node_type == "OR":
            conditions = node.get("conditions", [])
            all_traces = []
            any_satisfied = False
            branch_reasons = []

            for cond in conditions:
                res = cls.evaluate(cond, context)
                all_traces.extend(res.traces)
                if res.is_eligible:
                    any_satisfied = True
                else:
                    branch_reasons.extend(res.failing_reasons)

            return EvaluationResult(
                is_eligible=any_satisfied,
                traces=all_traces,
                failing_reasons=[] if any_satisfied else branch_reasons,
            )

        elif node_type == "NOT":
            sub_cond = node.get("condition", {})
            res = cls.evaluate(sub_cond, context)
            is_eligible = not res.is_eligible
            return EvaluationResult(
                is_eligible=is_eligible,
                traces=res.traces,
                failing_reasons=["Condition negated by NOT operator"] if not is_eligible else [],
            )

        else:
            # Leaf comparison node
            is_sat, traces = cls._evaluate_leaf(node, context)
            reasons = [traces[0].explanation] if not is_sat else []
            return EvaluationResult(
                is_eligible=is_sat,
                traces=traces,
                failing_reasons=reasons,
            )