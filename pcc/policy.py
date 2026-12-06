"""Release policy: required roles and test evidence by risk."""
import copy
import json

from pcc.register import InputError, RISKS

DEFAULT = {
    "required_roles": {
        "high": ["owner", "quality", "security"],
        "medium": ["owner", "quality"],
        "low": ["owner"],
    },
    "evidence_required": {"high": True, "medium": True, "low": False},
    "min_score": 0.9,
    "separation_of_duties": True,
}


def _check(policy):
    roles = policy["required_roles"]
    need = policy["evidence_required"]
    for risk in RISKS:
        if not isinstance(roles.get(risk), list) or not all(isinstance(r, str) for r in roles[risk]):
            raise InputError(f"policy: required_roles.{risk} must be a list of role names")
        if not isinstance(need.get(risk), bool):
            raise InputError(f"policy: evidence_required.{risk} must be true or false")
    score = policy["min_score"]
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
        raise InputError("policy: min_score must be a number from 0 to 1")
    if not isinstance(policy["separation_of_duties"], bool):
        raise InputError("policy: separation_of_duties must be true or false")


def load_policy(path=None):
    """Return the built-in policy, or the policy in a JSON file merged over it."""
    policy = copy.deepcopy(DEFAULT)
    if path:
        try:
            with open(path, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise InputError(f"policy {path}: {e}")
        if not isinstance(data, dict):
            raise InputError(f"policy {path}: top level must be an object")
        for key, value in data.items():
            if key not in policy:
                raise InputError(f"policy {path}: unknown key {key}")
            if isinstance(value, dict) and isinstance(policy[key], dict):
                policy[key].update(value)
            else:
                policy[key] = value
    _check(policy)
    return policy
