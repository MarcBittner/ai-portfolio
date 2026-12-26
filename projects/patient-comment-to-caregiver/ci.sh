ci_container 3306 "mysqladmin ping -h127.0.0.1 -uroot -pci" -e MYSQL_ROOT_PASSWORD=ci -e MYSQL_DATABASE=app mysql:8.4
export DATABASE_URL="mysql://root:ci@127.0.0.1:$CI_PORT/app"
ci_default
