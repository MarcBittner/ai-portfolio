# ci-tools: python
pw="ci-$RANDOM$RANDOM"
ci_container 1521 "healthcheck.sh" -e ORACLE_PASSWORD="$pw" -e APP_USER=rar -e APP_USER_PASSWORD="$pw" gvenzl/oracle-free:23-slim-faststart
export RAR_ORACLE_DSN="127.0.0.1:$CI_PORT/FREEPDB1" RAR_ORACLE_USER=rar RAR_ORACLE_PASSWORD="$pw"
ci_python
ci_image
