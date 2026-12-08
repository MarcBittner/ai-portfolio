---
id: dependency-failure
title: Downstream dependency failing
cause: dependency_failure
dimension: downstream
action: circuit_break
ratio_min: 3.0
explain_min: 0.5
---
## Symptoms
A service returns gateway timeouts and 504s only on requests that call one downstream dependency, with durations clustered at the client timeout. No deploy changed, and requests that do not call that downstream are healthy.

## Mitigation
Open the circuit breaker for the failing downstream so callers fail fast or use the degraded path, then contact the dependency owner. Changing the breaker is a mutating action and needs approval.

## Verify
Error rate falls once the breaker is open, and the dependency owner confirms recovery before the breaker is closed.
