import struct

from clocktimer import picture, rtp


def test_video_survives_packing_into_rtp_and_reading_back():
    frame = picture.render(1234)
    packets = rtp.video_packets(frame, stamp=77, seq=65530)
    got = rtp.read_video(packets)
    assert (got.stamp, got.data) == (77, frame)


def test_the_payload_header_is_laid_out_as_rfc_4175_says():
    packets = rtp.video_packets(picture.render(1), stamp=5, seq=0x1FFFF)
    first = packets[0]
    assert first[0] == 0x80 and struct.unpack("!I", first[4:8])[0] == 5
    assert struct.unpack("!H", first[12:14])[0] == 1  # high half of the sequence number
    length, line, offset = struct.unpack("!HHH", first[14:20])
    assert (length, line, offset & 0x7FFF) == (picture.WIDTH * 2, 0, 0)
    assert packets[-1][1] & 0x80 and not first[1] & 0x80  # marker on the last packet only


def test_the_32_bit_stamp_starts_again_at_zero_and_is_still_placed_right():
    near = 5 * 2**32 + 100
    assert rtp.unwrap(2**32 - 50, near) == 5 * 2**32 - 50
    assert rtp.unwrap(200, near - 300) == 5 * 2**32 + 200


def test_the_number_burned_into_a_picture_can_be_read():
    from clocktimer import counter

    for number in (0, 7, 43210, 99999, 123456):
        assert counter.read_number(picture.render(number)) == number
