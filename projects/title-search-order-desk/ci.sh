npm ci --no-audit --no-fund >/dev/null
cat > /tmp/dq-diag.cjs <<'JS'
try { require(process.cwd() + "/node_modules/@swc/core"); console.log("swc loads"); }
catch (e) { for (const c of [].concat(e.cause ?? e)) console.log(String(c.message), "|", String(c.cause?.message ?? "")); }
JS
node -v; which node; node /tmp/dq-diag.cjs
ls node_modules/@swc/ node_modules/@swc/core-linux-x64-gnu
env | cut -d= -f1 | grep -iE 'napi|swc|node|npm|^LD_' || true
