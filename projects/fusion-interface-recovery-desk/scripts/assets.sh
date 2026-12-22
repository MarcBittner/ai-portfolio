set -e
mkdir -p dist/web dist/sef
cp web/index.html web/style.css dist/web/
for n in vouchers grants; do
  npx xslt3 -xsl:xslt/$n.xsl -export:dist/sef/$n.sef.json -nogo
done
