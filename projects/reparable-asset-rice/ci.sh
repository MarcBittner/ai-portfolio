# ci-tools: python
pw="ci-$RANDOM$RANDOM"
# A loaded runner takes longer to open the database than ci_container waits for.
ci_container 1521 "for i in \$(seq 1 240); do healthcheck.sh \ci_container 1521 "healthcheck.sh" \ci_container 1521 "healthcheck.sh"  exit 0; sleep 1; done; exit 1" -e ORACLE_PASSWORD="$pw" -e APP_USER=rar -e APP_USER_PASSWORD="$pw" gvenzl/oracle-free:23-slim-faststart
export RAR_ORACLE_DSN="127.0.0.1:$CI_PORT/FREEPDB1" RAR_ORACLE_USER=rar RAR_ORACLE_PASSWORD="$pw"
ci_python
ci_image
