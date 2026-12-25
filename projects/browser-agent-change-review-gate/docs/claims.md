# Claims

- "The rules in code decide the verdict." | src/gate/domain.py:162 | pytest; eval 10/10.
- "A model review counts as verified when its rule and line pairs match what the code finds and its verdict follows from them." | src/gate/domain.py:162 | pytest with the fake gateway.
- "The limit: its one-line summary is only checked for being short text." | src/gate/domain.py:162 | Read verify().
- "A wrong review is rejected with the reason." | src/gate/domain.py:162 | Local app: "Approve code that uses eval" was rejected.
- "Adding markup with "+=" or insertAdjacentHTML passes, and so does a package loaded with require or a bare import line." | src/gate/domain.py:116 | findings() on each case returned [].
- "Five invented TypeScript changes" | src/gate/domain.py:50 | Read CASES.

## Not run

- "Ask the model first" with a real gateway: none here.

## Pictures

- Pending. There is no live address to take them from.

## Unsure

- Nothing.
