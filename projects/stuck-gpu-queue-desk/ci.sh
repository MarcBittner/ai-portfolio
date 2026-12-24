# The drain is also tested against real RabbitMQ brokers. 4.2 deletes a job that a quorum queue got back
# more than 20 times. Newer ones do not count a job that is given back.
# The check stays off RabbitMQ's own tools: run as root before the broker is up, they create a cookie it cannot read.
for v in 4.2 4; do
  ci_container 5672 "bash -c '</dev/tcp/127.0.0.1/5672'" "rabbitmq:$v"
  TEST_AMQP_URL="${TEST_AMQP_URL:+$TEST_AMQP_URL,}amqp://guest:guest@127.0.0.1:$CI_PORT/%2F"
done
export TEST_AMQP_URL
ci_default
