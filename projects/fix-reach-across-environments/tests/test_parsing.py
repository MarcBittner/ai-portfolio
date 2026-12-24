import pytest

from fixreach.debver import compare
from fixreach.dockerfile import final_build, parse_apt

# Orderings worked out from the Debian policy rules for versions.
ORDERED = [
    ("3.0.15-1~deb12u1", "3.0.15-1~deb12u2"),
    ("3.0.9-1", "3.0.15-1"),
    ("1.0~rc1", "1.0"),
    ("2.9.14+dfsg-1.3~deb12u1", "2.9.14+dfsg-1.3~deb12u2"),
    ("9.9-1", "1:1.0-1"),
    ("1.0", "1.0a"),
    ("1.0a", "1.0+"),
]


@pytest.mark.parametrize("low,high", ORDERED)
def test_debian_order(low, high):
    assert compare(low, high) == -1
    assert compare(high, low) == 1
    assert compare(low, low) == 0


def test_only_the_final_stage_and_its_ancestors_ship():
    text = """
ARG REG=ghcr.io/example
FROM ${REG}/base-node:20 AS build
RUN apt-get update && apt-get install -y git
FROM --platform=linux/amd64 ${REG}/base-python:3.11 AS deps
RUN apt-get update && \\
    apt-get install -y --no-install-recommends \\
    libxml2 curl=8.0-1
FROM deps
RUN echo ok
"""
    build = final_build(text)
    assert build.base == "ghcr.io/example/base-python:3.11"
    assert build.installs == ["apt-get update && apt-get install -y --no-install-recommends libxml2 curl=8.0-1"]


def test_apt_commands_are_read_as_packages():
    assert parse_apt("apt-get update && apt-get install -y libssl3 curl=8.0-1; rm -rf /x") == (
        False,
        [("libssl3", None), ("curl", "8.0-1")],
    )
    assert parse_apt("apt-get update && apt-get -y upgrade") == (True, [])


def test_a_dockerfile_without_from_is_refused():
    with pytest.raises(ValueError):
        final_build("RUN echo")


def test_a_huge_version_number_does_not_crash():
    assert compare("1." + "9" * 6000, "1.1") == 1


def test_arg_lines_cannot_expand_without_limit():
    text = "ARG A=xxxxxxxxxx\n" + "".join("ARG A=$A$A$A$A$A$A$A$A\n" for _ in range(12)) + "FROM $A\n"
    with pytest.raises(ValueError, match="too long"):
        final_build(text)


def test_an_odd_epoch_does_not_crash():
    assert compare("²:1", "1") != 0
    assert compare("9" * 5000 + ":1", "1:1") == 1
