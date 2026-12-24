"""What is left after the move: the part a `moved` block cannot fix."""

from helpers import gone, new, plan

from bumpdesk.match import match, predict
from bumpdesk.plan import parse_plan


def left_over(raw):
    p = parse_plan(raw)
    m = match(p)
    return predict(p, m.moves[0], m.moves)


def test_rename_alone_leaves_nothing():
    raw = plan(
        gone("aws_sqs_queue.dlq", id="u", arn="a", name="x", delay_seconds=0),
        new('aws_sqs_queue.this["dlq"]', ["id", "arn"], name="x", delay_seconds=0),
    )
    assert left_over(raw) == []


def test_encryption_default_still_replaces_the_database_after_the_move():
    raw = plan(
        gone("aws_db_instance.this", id="d", identifier="audit", storage_encrypted=False, instance_class="db.m"),
        new("module.pg.aws_db_instance.main", ["id"], identifier="audit", storage_encrypted=True, instance_class="db.l"),
    )
    diffs = {d.attribute: d.forces for d in left_over(raw)}
    assert diffs == {"storage_encrypted": True, "instance_class": False}


def test_a_nat_gateway_moved_onto_the_wrong_subnet_is_forced():
    raw = plan(
        gone("aws_subnet.p[0]", id="s-b", cidr_block="10.0.0.0/24"),
        gone("aws_subnet.p[1]", id="s-a", cidr_block="10.0.1.0/24"),
        gone("aws_nat_gateway.n[0]", id="nat-0", subnet_id="s-b"),
        new('aws_subnet.p["a"]', ["id"], cidr_block="10.0.1.0/24"),
        new('aws_subnet.p["b"]', ["id"], cidr_block="10.0.0.0/24"),
        new('aws_nat_gateway.n["a"]', ["id", "subnet_id"]),
        resources=[("aws_nat_gateway.n", {"subnet_id": ["aws_subnet.p", "each.key"]})],
    )
    result = match(parse_plan(raw))
    # nat-0 sits in subnet b, so it cannot become the gateway of zone a.
    assert 'aws_nat_gateway.n["a"]' not in {m.target.address for m in result.moves}
    assert [c.address for c in result.gone] == ["aws_nat_gateway.n[0]"]


def test_null_and_empty_are_the_same_setting():
    raw = plan(
        gone("aws_sqs_queue.a", id="u", name="x", tags=None, policy=""),
        new("aws_sqs_queue.b", ["id"], name="x", tags={}, policy=None),
    )
    assert left_over(raw) == []
