#!/bin/bash
set -u
base=projects/fxspa-demo
python3 scripts/demo-lint.py "$base" || { echo "golden fixture must pass"; exit 1; }
bad=0
t=$(mktemp -d)
m() {
  local name="$1"; shift
  rm -rf "$t/p"; cp -r "$base" "$t/p"
  ( cd "$t/p" && eval "$@" )
  if python3 scripts/demo-lint.py "$t/p" >/dev/null; then echo "NOT CAUGHT: $name"; bad=1; else echo "caught: $name"; fi
}
m no-why-section "sed -i '/Why this fits/d' README.md"
m no-technical-section "sed -i '/Technical details/d' README.md"
m readme-no-affiliation "sed -i '/Independent portfolio demo/d' README.md"
m fe-no-affiliation "sed -i 's/Independent portfolio demo built for/Built for/' public/index.html src/fxspa/static/index.html"
m no-synthetic "sed -i 's/synthetic/made-up/g' public/index.html src/fxspa/static/index.html"
m fallback "echo '<p>fallback</p>' >> public/index.html"
m qwen "echo '<p>Qwen</p>' >> public/index.html"
m small-model "echo '<p>small model</p>' >> public/index.html"
m localhost "echo '<script>fetch(\"http://localhost:1\")</script>' >> public/index.html"
m 127 "echo '<script>fetch(\"http://127.0.0.1:1\")</script>' >> public/index.html"
m remote-img "echo '<img src=\"https://example.com/a.png\">' >> public/index.html"
m unsplash-readme "echo unsplash >> README.md"
m unsplash-src "echo '// unsplash' >> src/fxspa/__init__.py"
m logo-file "touch public/company-logo.svg"
m no-dockerfile "rm Dockerfile"
m no-oracle-conf "rm oracle.conf"
m no-verify-walk "rm verify-walk.json"
exit $bad
