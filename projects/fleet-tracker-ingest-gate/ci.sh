ci_service postgres
ci_container 5672 "nc -z 127.0.0.1 5672" rabbitmq:3-alpine
export AMQP_URL="amqp://127.0.0.1:$CI_PORT"
ci_node
ci_image
