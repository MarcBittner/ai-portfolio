"""Pairing deleted and created addresses. Each expected pair was worked out by hand from the attributes."""

import time

import pytest
from helpers import gone, new, plan

from bumpdesk.match import match
from bumpdesk.plan import PlanError, parse_plan


def moves(raw):
    return {m.target.address: m.source.address for m in match(parse_plan(raw)).moves}


def test_subnets_pair_by_what_they_are_not_by_position():
    raw = plan(
        gone("aws_subnet.private[0]", id="s-b", cidr_block="10.0.0.0/24", availability_zone="us-east-1b"),
        gone("aws_subnet.private[1]", id="s-a", cidr_block="10.0.1.0/24", availability_zone="us-east-1a"),
        new('aws_subnet.private["us-east-1a"]', cidr_block="10.0.1.0/24", availability_zone="us-east-1a"),
        new('aws_subnet.private["us-east-1b"]', cidr_block="10.0.0.0/24", availability_zone="us-east-1b"),
    )
    assert moves(raw) == {
        'aws_subnet.private["us-east-1a"]': "aws_subnet.private[1]",
        'aws_subnet.private["us-east-1b"]': "aws_subnet.private[0]",
    }


def test_nat_gateway_and_its_address_are_proven_through_the_subnet():
    raw = plan(
        gone("aws_subnet.public[0]", id="s-b", cidr_block="10.0.0.0/24", availability_zone="b"),
        gone("aws_subnet.public[1]", id="s-a", cidr_block="10.0.1.0/24", availability_zone="a"),
        gone("aws_nat_gateway.this[0]", id="nat-0", subnet_id="s-b", allocation_id="eip-x"),
        gone("aws_nat_gateway.this[1]", id="nat-1", subnet_id="s-a", allocation_id="eip-y"),
        gone("aws_eip.nat[0]", id="eip-x"),
        gone("aws_eip.nat[1]", id="eip-y"),
        new('aws_subnet.public["a"]', ["id"], cidr_block="10.0.1.0/24", availability_zone="a"),
        new('aws_subnet.public["b"]', ["id"], cidr_block="10.0.0.0/24", availability_zone="b"),
        new('aws_nat_gateway.egress["a"]', ["id", "subnet_id", "allocation_id"]),
        new('aws_nat_gateway.egress["b"]', ["id", "subnet_id", "allocation_id"]),
        new('aws_eip.egress["a"]', ["id"]),
        new('aws_eip.egress["b"]', ["id"]),
        resources=[("aws_nat_gateway.egress", {
            "subnet_id": ["aws_subnet.public", "each.key"], "allocation_id": ["aws_eip.egress", "each.key"]})],
    )
    got = moves(raw)
    assert got['aws_nat_gateway.egress["a"]'] == "aws_nat_gateway.this[1]"
    assert got['aws_eip.egress["a"]'] == "aws_eip.nat[1]"
    assert got['aws_eip.egress["b"]'] == "aws_eip.nat[0]"


def test_two_keys_with_nothing_to_tell_them_apart_are_a_question():
    raw = plan(
        gone("aws_kms_key.primary", id="k1", description="Platform key"),
        gone("aws_kms_key.secondary", id="k2", description="Platform key"),
        new('aws_kms_key.this["database"]', ["id"], description="Platform key"),
        new('aws_kms_key.this["queues"]', ["id"], description="Platform key"),
    )
    result = match(parse_plan(raw))
    assert result.moves == []
    assert {q.address: [o.address for o in options] for q, options in result.open.items()} == {
        'aws_kms_key.this["database"]': ["aws_kms_key.primary", "aws_kms_key.secondary"],
        'aws_kms_key.this["queues"]': ["aws_kms_key.primary", "aws_kms_key.secondary"],
    }


def test_one_key_for_one_key_is_still_a_question():
    raw = plan(gone("aws_kms_key.a", id="k1"), new("aws_kms_key.b", ["id"]))
    result = match(parse_plan(raw))
    assert not result.moves and len(result.open) == 1


def test_a_different_name_is_a_real_deletion():
    raw = plan(gone("aws_sqs_queue.dlq", id="q", name="old-dlq"), new("aws_sqs_queue.this", ["id"], name="new-dlq"))
    result = match(parse_plan(raw))
    assert not result.moves and not result.open
    assert [c.address for c in result.gone] == ["aws_sqs_queue.dlq"]


def test_same_identity_twice_is_never_guessed():
    # The same bucket name created through two provider aliases: a name alone cannot say which one is the old bucket.
    raw = plan(
        gone("aws_sqs_queue.a", id="q", name="jobs"),
        new("aws_sqs_queue.east", ["id"], name="jobs"),
        new("aws_sqs_queue.west", ["id"], name="jobs"),
    )
    result = match(parse_plan(raw))
    assert not result.moves and len(result.open) == 2


def test_a_type_the_tool_does_not_know_is_a_question():
    raw = plan(gone("aws_thing.a", id="1", name="x"), new("aws_thing.b", ["id"], name="x"))
    result = match(parse_plan(raw))
    assert not result.moves and len(result.open) == 1


def test_a_huge_plan_is_refused_and_a_large_one_is_quick():
    def queues(n):
        return plan(*(gone(f"aws_sqs_queue.q[{i}]", id=str(i), name=f"q{i}") for i in range(n)),
                    *(new(f'aws_sqs_queue.q["{i}"]', ["id"], name=f"q{i}") for i in range(n)))
    start = time.monotonic()
    assert len(moves(queues(100))) == 100
    assert time.monotonic() - start < 3
    with pytest.raises(PlanError, match="Split the plan"):
        match(parse_plan(queues(101)))
