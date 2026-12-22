package demo.voice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import org.junit.jupiter.api.Test;

class ProtocolTest {
    @Test
    void sipResponseEchoesTheDialogAndParsesBack() {
        var invite = SipMessage.of("INVITE sip:queue@desk.invalid SIP/2.0",
            Map.of("Via", "SIP/2.0/UDP a", "From", "<sip:a@x>;tag=1", "To", "<sip:q@y>", "Call-ID", "c1", "CSeq", "1 INVITE"),
            new Sdp("10.0.0.5", 4000).encode());
        var parsed = SipMessage.parse(invite.encode());
        assertThat(parsed.method()).isEqualTo("INVITE");
        assertThat(Sdp.parse(parsed.body())).isEqualTo(new Sdp("10.0.0.5", 4000));
        var ok = SipMessage.parse(parsed.reply(200, "OK", "").encode());
        assertThat(ok.status()).isEqualTo(200);
        assertThat(ok.header("call-id")).isEqualTo("c1");
        assertThat(ok.header("To")).contains(";tag=");
    }

    @Test
    void truncatedSipIsRejected() {
        assertThatThrownBy(() -> SipMessage.parse("SIP/2.0 200 OK\r\nContent-Length: 10\r\n\r\nabc"))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void lossJitterAndScoreFollowTheArrivals() {
        var stats = new Rtp.Stats();
        for (int i = 0; i < 50; i++) {
            if (i % 10 == 3) continue;
            byte[] wire = Rtp.encode(i, i * 160L, 9);
            stats.accept(Rtp.decode(wire, wire.length), i * 20 + (i % 2 == 0 ? 0 : 40));
        }
        assertThat(stats.lossPercent(50)).isEqualTo(10.0);
        assertThat(stats.jitterMs()).isGreaterThan(20);
        assertThat(Rtp.mos(10, stats.jitterMs())).isLessThan(Rtp.mos(0, 0));
    }
}
