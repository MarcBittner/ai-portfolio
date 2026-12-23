"""Spanner holds stock and orders; Pub/Sub carries order messages and dead letters."""

import json
import os
import uuid
from dataclasses import asdict

from google.api_core import exceptions
from google.cloud import pubsub_v1, spanner

from .shop import Order, decide

STOCK_TABLE = (
    "CREATE TABLE Stock (Drop_ STRING(36) NOT NULL, Size STRING(4) NOT NULL, Available INT64 NOT NULL) "
    "PRIMARY KEY (Drop_, Size)"
)
ORDERS_TABLE = (
    "CREATE TABLE Orders (Drop_ STRING(36) NOT NULL, OrderKey STRING(64) NOT NULL, OrderId STRING(16) NOT NULL, "
    "Size STRING(4) NOT NULL, Qty INT64 NOT NULL, Status STRING(16) NOT NULL) PRIMARY KEY (Drop_, OrderKey)"
)
ORDER_COLUMNS = ("Drop_", "OrderKey", "OrderId", "Size", "Qty", "Status")


class GcpBackend:
    name = "Spanner and Pub/Sub (Google's local emulators)"

    def __init__(self, project=None, instance="drop-day", database="shop"):
        project = project or os.environ.get("GOOGLE_CLOUD_PROJECT", "drop-day-demo")
        self.drop = ""
        self.dead = self.pending = 0
        self._spanner(project, instance, database)
        self.publisher = pubsub_v1.PublisherClient()
        self.subscriber = pubsub_v1.SubscriberClient()
        self.topic, self.sub = self._topic(project, "orders")
        self.dead_topic, self.dead_sub = self._topic(project, "orders-dead-letter")

    def _spanner(self, project, instance_id, database_id):
        client = spanner.Client(project=project, disable_builtin_metrics=True)
        config = f"{client.project_name}/instanceConfigs/emulator-config"
        instance = client.instance(instance_id, configuration_name=config, node_count=1)
        try:
            instance.create().result(60)
        except exceptions.AlreadyExists:
            pass
        self.db = instance.database(database_id, ddl_statements=[STOCK_TABLE, ORDERS_TABLE])
        try:
            self.db.create().result(60)
        except exceptions.AlreadyExists:
            pass

    def _topic(self, project, name):
        topic = self.publisher.topic_path(project, name)
        sub = self.subscriber.subscription_path(project, f"{name}-worker")
        try:
            self.publisher.create_topic(name=topic, timeout=30)
        except exceptions.AlreadyExists:
            pass
        try:
            self.subscriber.create_subscription(name=sub, topic=topic, ack_deadline_seconds=60, timeout=30)
        except exceptions.AlreadyExists:
            pass
        return topic, sub

    def reset(self, stock):
        # Leftovers exist only if an earlier run stopped early or left dead letters unreplayed.
        for sub, left in ((self.sub, self.pending), (self.dead_sub, self.dead)):
            if left:
                self._drain(sub, left)
        old, self.drop, self.dead, self.pending = self.drop, str(uuid.uuid4()), 0, 0
        with self.db.batch() as batch:
            if old:
                gone = spanner.KeySet(ranges=[spanner.KeyRange(start_closed=[old], end_closed=[old])])
                batch.delete("Stock", gone)
                batch.delete("Orders", gone)
            batch.insert("Stock", ("Drop_", "Size", "Available"), [(self.drop, s, n) for s, n in stock.items()])

    def _send(self, topic, orders):
        futures = [self.publisher.publish(topic, json.dumps(asdict(o)).encode()) for o in orders]
        for future in futures:
            future.result(30)

    def publish(self, orders):
        self._send(self.topic, orders)
        self.pending += len(orders)

    def _pull(self, sub, wait):
        try:
            return self.subscriber.pull(subscription=sub, max_messages=100, timeout=wait).received_messages
        except exceptions.DeadlineExceeded:
            return []

    def _drain(self, sub, expected):
        orders, empty = [], 0
        while len(orders) < expected and empty < 3:
            received = self._pull(sub, 5)
            empty = 0 if received else empty + 1
            if received:
                orders += [Order(**json.loads(r.message.data)) for r in received]
                self.subscriber.acknowledge(subscription=sub, ack_ids=[r.ack_id for r in received])
        return orders

    def consume(self, handle):
        empty = 0
        while self.pending and empty < 3:
            received = self._pull(self.sub, 10)
            empty = 0 if received else empty + 1
            done, retry = [], []
            for r in received:
                order = Order(**json.loads(r.message.data))
                (done if handle(order, r.message.message_id) else retry).append(r.ack_id)
            if done:
                self.subscriber.acknowledge(subscription=self.sub, ack_ids=done)
                self.pending -= len(done)
            if retry:
                self.subscriber.modify_ack_deadline(subscription=self.sub, ack_ids=retry, ack_deadline_seconds=0)

    def reserve(self, key, order):
        drop = self.drop

        def work(txn):
            seen = list(txn.read("Orders", ("OrderKey",), spanner.KeySet(keys=[(drop, key)])))
            [available] = next(iter(txn.read("Stock", ("Available",), spanner.KeySet(keys=[(drop, order.size)]))))
            result = decide(order, bool(seen), available)
            if result == "reserved":
                txn.update("Stock", ("Drop_", "Size", "Available"), [(drop, order.size, available - order.qty)])
            if result != "repeat":
                txn.insert("Orders", ORDER_COLUMNS, [(drop, key, order.order_id, order.size, order.qty, result)])
            return result

        return self.db.run_in_transaction(work)

    def dead_letter(self, order):
        self._send(self.dead_topic, [order])
        self.dead += 1

    def take_dead_letters(self):
        orders = self._drain(self.dead_sub, self.dead)
        self.dead -= len(orders)
        return orders

    def dead_letter_count(self):
        return self.dead

    def _query(self, sql):
        with self.db.snapshot() as snap:
            return list(
                snap.execute_sql(sql, params={"d": self.drop}, param_types={"d": spanner.param_types.STRING})
            )

    def available(self):
        return {size: n for size, n in self._query("SELECT Size, Available FROM Stock WHERE Drop_ = @d")}

    def reserved_lines(self):
        sql = "SELECT OrderId, Size, Qty FROM Orders WHERE Drop_ = @d AND Status = 'reserved'"
        return [tuple(row) for row in self._query(sql)]
