# The tests run the rules with the real program, so fetch it first when the runner has none.
if ! command -v opa >/dev/null; then
  sh get-opa.sh "$scratch/opa"
  export PATH="$scratch/opa:$PATH"
fi
ci_default
