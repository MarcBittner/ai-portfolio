package ringcheck

import ringcheck.core.*
import spock.lang.Specification

import java.time.LocalDate
import java.time.ZoneId

import static ringcheck.NightSpec.alarm
import static ringcheck.NightSpec.clock
import static ringcheck.core.Repair.*

class PlannerSpec extends Specification {
    static final SPRING = Night.of(LocalDate.parse('2027-03-13'))
    static final EAST = NightSpec.EAST

    static Planner.Plan plan(Map m) {
        def firmware = m.firmware ?: '4.2.0'
        def wish = new Wish(ZoneId.of(m.zone ?: 'America/New_York'), [alarm(m.wants ?: '06:30')])
        def held = new Held(m.holds ?: 7, firmware, m.drift ?: 0, [alarm(m.has ?: '06:30')], clock(m.clock ?: EAST), [], null, null)
        def current = new Document(m.current ?: 7, wish.alarms(), clock(m.sent ?: m.clock ?: EAST), [], null, null)
        Planner.plan(new Planner.Situation(wish, held, current, m.online != false, m.push != false, (m.failed ?: []) as Set), SPRING)
    }

    def "#situation: #repair"() {
        expect:
        plan(given).chosen() == repair

        where:
        situation                                  | given                                                         || repair
        'rings right'                              | [:]                                                           || null
        'behind, but tonight is right'             | [holds: 6]                                                    || null
        'change never arrived'                     | [holds: 6, has: '07:30']                                      || RESEND
        'claims the version, has old content'      | [has: '07:30']                                                || REISSUE
        'slow clock'                               | [drift: -660]                                                 || REISSUE
        'wrong clock rule was sent'                | [zone: 'America/Phoenix', clock: 'MST7MDT,M3.2.0,M11.1.0']    || REISSUE
        'fixed offset over the clock change'       | [firmware: '3.6.2', clock: -300]                              || RING_TIMES
        'same, stale as well'                      | [firmware: '3.6.2', clock: -300, holds: 6, has: '07:30']      || RING_TIMES
        'same, firmware too old for ring times'    | [firmware: '3.3.9', clock: -300]                              || PHONE
        'same, ring times known not to take'       | [firmware: '3.6.2', clock: -300, failed: [RING_TIMES]]        || PHONE
        'offline'                                  | [holds: 6, has: '07:30', online: false]                       || PHONE
        'offline and phone notifications off'      | [holds: 6, has: '07:30', online: false, push: false]          || null
    }

    def "the plan says why each cheaper repair was passed over"() {
        when:
        def p = plan(firmware: '3.6.2', clock: -300)

        then:
        p.options()*.repair() == [RESEND, REISSUE, RING_TIMES]
        p.options()*.works() == [false, false, true]
        p.options()[0].why().contains('already holds version 7')
        p.options()[1].why().contains('07:30')
    }

    def "the chosen document really puts the ring where the customer wants it"() {
        given:
        def wish = new Wish(ZoneId.of('America/New_York'), [alarm('06:30')])
        def held = new Held(7, '3.6.2', 0, [alarm('06:30')], clock(-300), [], null, null)
        def p = plan(firmware: '3.6.2', clock: -300)

        expect:
        p.document().version() == 8
        SPRING.judge(wish, held.apply(p.document())).every { !it.wrong() }
        Night.of(LocalDate.parse('2027-03-14')).judge(wish, held.apply(p.document())).every { !it.wrong() }
    }

    def "a document the device already has changes nothing"() {
        given:
        def held = new Held(7, '4.2.0', 0, [alarm('07:30')], clock(EAST), [], null, null)
        def doc = new Document(7, [alarm('06:30')], clock(EAST), [], null, null)

        expect:
        held.apply(doc).is(held)
        !held.carries(doc)
        held.apply(new Document(8, [alarm('06:30')], clock(EAST), [], null, null)).carries(doc)
    }

    def "when the list runs out the plan says so, and the check of that evening asks for the new offset"() {
        given:
        def wish = new Wish(ZoneId.of('America/New_York'), [alarm('06:30')])
        def held = new Held(7, '3.6.2', 0, [alarm('06:30')], clock(-300), [], null, null)
        def p = plan(firmware: '3.6.2', clock: -300)
        def later = held.apply(p.document())
        def tuesday = Night.of(LocalDate.parse('2027-03-16'))

        expect: '72 hours after Saturday 20:00 Pacific, which is 23:00 in New York before the change'
        p.options()[2].why().endsWith('The list ends on Wed 17 March at 00:00. The check on the evening before then asks for the new offset.')

        and:
        tuesday.judge(wish, later)*.verdict() == [Outcome.Verdict.LATE]
        Planner.plan(new Planner.Situation(wish, later, p.document(), true, true, [] as Set), tuesday).chosen() == REISSUE
    }
}
