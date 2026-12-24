# The drain is also tested against a real RabbitMQ.
# The check stays off RabbitMQ's own tools: run as root before the broker is up, they create a cookie it cannot read.
ci_container 5672 "bash -c '</dev/tcp/127.0.0.1/5672'" rabbitmq:4
export TEST_AMQP_URL="amqp://guest:guest@127.0.0.1:$CI_PORT/%2F"
ci_default
