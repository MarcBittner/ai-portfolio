# ci-tools: node python
# The page is built from the PHP library, so Composer has to run before the web build.
(cd php && ci_php)
(cd web && ci_node)
ci_python
