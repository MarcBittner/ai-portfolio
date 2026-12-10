# Rules for the coding agent

1. Write the tests before the code. At least one new test must fail on the current code.
2. Test every branch, including the boundary the spec names. Coverage of the module must stay at 90% or more.
3. Change both `check` and `screen`: what the rule decides is what the user must see.
4. Plain Python only: no imports, no classes, no while loops.
5. Never edit the gate. A refused change is fixed, not argued with.
