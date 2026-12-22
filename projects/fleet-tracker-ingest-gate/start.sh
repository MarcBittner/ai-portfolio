#!/bin/sh
# The demo carries its own PostgreSQL and RabbitMQ; set DATABASE_URL or AMQP_URL to use external ones.
set -e
if [ -z "$AMQP_URL" ]; then
  rm -rf /tmp/mq && mkdir -p /tmp/mq/log
  printf 'listeners.tcp.local = 127.0.0.1:5672\nvm_memory_high_watermark.absolute = 220MB\ndisk_free_limit.absolute = 50MB\n' > /tmp/mq/rabbitmq.conf
  echo '[].' > /tmp/mq/plugins
  HOME=/tmp/mq RABBITMQ_MNESIA_BASE=/tmp/mq/data RABBITMQ_LOG_BASE=/tmp/mq/log RABBITMQ_ENABLED_PLUGINS_FILE=/tmp/mq/plugins \
    RABBITMQ_CONFIG_FILE=/tmp/mq/rabbitmq.conf RABBITMQ_NODENAME=rabbit@localhost ERL_EPMD_ADDRESS=127.0.0.1 \
    RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS="+S 1:1 +sbwt none +sbwtdcpu none +sbwtdio none +SDio 8" RABBITMQ_IO_THREAD_POOL_SIZE=8 \
    /usr/lib/rabbitmq/bin/rabbitmq-server > /tmp/mq/log/boot.log 2>&1 &
  export AMQP_URL="amqp://127.0.0.1:5672"
fi
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec node --max-old-space-size=64 dist/server.js
