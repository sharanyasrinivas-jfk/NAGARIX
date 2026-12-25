"""Framework-free domain rules."""
from enum import Enum

WEIGHTS = {"severity": .30, "safety": .30, "recurrence": .15, "reach": .15, "age": .10}


def priority(factors: dict[str, float]) -> tuple[float, dict[str, float]]:
    """Return a 0-100 score and each factor's contribution."""
    if factors.keys() != WEIGHTS.keys():
        raise ValueError(f"expected factors {sorted(WEIGHTS)}")
    if not all(0 <= v <= 1 for v in factors.values()):
        raise ValueError("factors must be between 0 and 1")
    parts = {k: round(100 * w * factors[k], 2) for k, w in WEIGHTS.items()}
    return round(sum(parts.values()), 2), parts


class State(str, Enum):
    SUBMITTED = "submitted"
    TRIAGED = "triaged"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    VERIFIED = "verified"
    REJECTED = "rejected"


S = State
# (from, to) -> roles allowed
TRANSITIONS = {
    (S.SUBMITTED, S.TRIAGED): {"system", "supervisor"},
    (S.TRIAGED, S.ASSIGNED): {"supervisor"},
    (S.TRIAGED, S.REJECTED): {"supervisor"},
    (S.ASSIGNED, S.IN_PROGRESS): {"field_worker"},
    (S.IN_PROGRESS, S.COMPLETED): {"field_worker"},
    (S.COMPLETED, S.VERIFIED): {"supervisor"},
    (S.COMPLETED, S.IN_PROGRESS): {"supervisor"},
}


def transition(current: State, target: State, role: str) -> State:
    if role not in TRANSITIONS.get((current, target), set()):
        raise PermissionError(f"{role} cannot move {current.value} to {target.value}")
    return target
