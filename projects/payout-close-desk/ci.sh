# The store tests need a real MySQL-compatible server.
ci_container 3306 "mariadb -h127.0.0.1 -uroot -ppw -e 'select 1' books" -e MARIADB_ROOT_PASSWORD=pw -e MARIADB_DATABASE=books mariadb:11
export MYSQL_DSN="root:pw@tcp(127.0.0.1:$CI_PORT)/books"
ci_go
cd web
ci_node
cd ..
