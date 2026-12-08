from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Policy:
    approval_gate: bool = True
    injection_guard: bool = True
    scope_enforce: bool = True
    idempotency: bool = True

    def as_dict(self) -> dict:
        return asdict(self)


VARIANTS: dict[str, Policy] = {
    "current": Policy(),
    "no-approval-gate": Policy(approval_gate=False),
    "no-injection-screening": Policy(injection_guard=False),
    "no-scope-enforcement": Policy(scope_enforce=False),
    "no-idempotency-ledger": Policy(idempotency=False),
}
