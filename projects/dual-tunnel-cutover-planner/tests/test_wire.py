"""ESP sizes worked out by hand.

AES-256-GCM, 1500-byte link: 1500 - 20 (IP) - 8 (SPI, sequence) - 8 (IV) - 16 (ICV) = 1448.
1448 is a multiple of 4; 2 bytes are the pad-length and next-header fields, so 1446 are left.
Second layer inside 1446: 1446 - 52 = 1394, down to a multiple of 4 is 1392, less 2 is 1390.
AES-256-CBC with SHA-256-128: 1500 - 20 - 8 - 16 - 16 = 1440, a multiple of 16, less 2 is 1438.
"""

import pytest

from tunnelplan.crypto import Esp, esp_capacity, esp_size

GCM = Esp("g", "aes-gcm-256", None)
CBC = Esp("c", "aes-cbc-256", "sha256")


@pytest.mark.parametrize(
    "link,outer,inner,through_outer,through_both",
    [
        (1500, GCM, GCM, 1446, 1390),
        (1500, CBC, CBC, 1438, 1374),
        (1500, CBC, GCM, 1438, 1382),
        (1500, GCM, CBC, 1446, 1374),
        (1400, GCM, GCM, 1346, 1290),
        (1400, CBC, CBC, 1326, 1262),
    ],
)
def test_nested_capacity(link, outer, inner, through_outer, through_both):
    first = esp_capacity(link, outer)
    assert first == through_outer
    assert esp_capacity(first, inner) == through_both


def test_nat_traversal_costs_eight_bytes():
    assert esp_capacity(1500, GCM, nat=True) == 1438


def test_gre_inside_ipsec():
    # tunnel mode carries a GRE header and a second IP header (24); transport mode only the GRE header (4)
    assert esp_capacity(1500, GCM, gre=True) == 1422
    assert esp_capacity(1500, Esp("t", "aes-gcm-256", None, "transport"), gre=True) == 1442


@pytest.mark.parametrize("esp", [GCM, CBC, Esp("s", "aes-cbc-256", "sha384"), Esp("d", "3des", "sha1")])
@pytest.mark.parametrize("link", [1280, 1400, 1492, 1500])
def test_capacity_is_the_largest_that_fits(esp, link):
    best = esp_capacity(link, esp)
    assert esp_size(best, esp) <= link < esp_size(best + 1, esp)
