from celery import Celery

app = Celery("cycle_desk", broker="memory://", backend="cache+memory://")
app.conf.task_always_eager = True
app.conf.task_eager_propagates = True
app.autodiscover_tasks(["cycle_desk.ledger"])
