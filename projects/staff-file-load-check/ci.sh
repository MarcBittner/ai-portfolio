# ci-tools: node java
ci_container 3306 "mysql -h127.0.0.1 -uroot -pci -e 'select 1' app" -e MYSQL_ROOT_PASSWORD=ci -e MYSQL_DATABASE=app mysql:8.0
export DB_URL="jdbc:mysql://127.0.0.1:$CI_PORT/app" DB_PASSWORD=ci
ci_default
