# ci-tools: java node
ci_container 3306 "healthcheck.sh --connect --innodb_initialized" -e MARIADB_ROOT_PASSWORD=ci -e MARIADB_DATABASE=app mariadb:10.11
export MARIADB_URL="jdbc:mariadb://127.0.0.1:$CI_PORT/app?user=root&password=ci"
ci_container 1883 "mosquitto_pub -t ci -m up" eclipse-mosquitto:2 mosquitto -c /mosquitto-no-auth.conf
export MQTT_URL="tcp://127.0.0.1:$CI_PORT"
ci_default
