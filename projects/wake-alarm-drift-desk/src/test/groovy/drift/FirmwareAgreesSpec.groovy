package drift

import drift.rig.Firmware
import drift.rule.*
import spock.lang.Specification

import java.time.*

import static drift.Cases.*

/** The predictor does date arithmetic. The device ticks through every minute. They share no code and must agree. */
class FirmwareAgreesSpec extends Specification {

    def "prediction equals what the firmware does around #start"() {
        given:
        def random = new Random(66)
        def clocks = [LA, 'America/New_York', 'America/Halifax', 'America/Phoenix', -480, -420, -450]

        expect:
        500.times {
            def days = DAILY.findAll { random.nextInt(4) > 0 }
            def h = held(String.format('%02d:%02d', random.nextInt(24), random.nextInt(4) * 15), days, clocks[random.nextInt(clocks.size())])
            def from = Instant.parse(start) + Duration.ofMinutes(random.nextInt(48 * 60))
            def rings = new Firmware(h).run(from, from + Duration.ofDays(3))
            def predicted = []
            def t = from
            while (true) {
                def next = NextRing.of(h, t)
                if (next.empty || next.get() > from + Duration.ofDays(3)) break
                predicted << next.get()
                t = next.get()
            }
            assert rings == predicted: "$h from $from"
        }

        where:
        start << ['2027-03-12T00:00:00Z', '2027-11-05T00:00:00Z', '2027-06-01T00:00:00Z']
    }

    def "a repair that promises the right time keeps the promise on the device around #start"() {
        given:
        def random = new Random(67)
        def sent = 0

        expect:
        400.times {
            def saved = routine(String.format('%02d:%02d', random.nextInt(24), random.nextInt(4) * 15), DAILY.findAll { random.nextInt(4) > 0 },
                [LA, 'America/Denver', 'America/Phoenix'][random.nextInt(3)])
            def h = held('07:00', DAILY, random.nextBoolean() ? LA : -480, true, 6)
            def now = Instant.parse(start) + Duration.ofMinutes(random.nextInt(48 * 60))
            def plan = RepairPlan.of(new Situation(saved, 7, h, 6, true, now, false))
            if (plan.action() == RepairPlan.Action.SEND) {
                sent++
                def first = new Firmware(h.apply(plan.message())).run(now, now + Duration.ofDays(8))[0]
                assert first == NextRing.of(saved, now).orElse(null): "$saved at $now"
            }
        }
        sent > 300

        where:
        start << ['2027-03-12T00:00:00Z', '2027-11-05T00:00:00Z']
    }
}
