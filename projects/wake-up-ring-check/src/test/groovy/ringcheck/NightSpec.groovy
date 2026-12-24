package ringcheck

import ringcheck.core.*
import spock.lang.Specification

import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

import static ringcheck.core.Outcome.Verdict.*

/** Every instant here was worked out by hand from the US and Canadian clock change rules. */
class NightSpec extends Specification {
    static final EAST = 'EST5EDT,M3.2.0,M11.1.0'
    static final SPRING = '2027-03-13', ORDINARY = '2027-03-11', AUTUMN = '2027-11-06'

    static Alarm alarm(String time, Map more = [:]) {
        new Alarm(more.id ?: 'a1', LocalTime.parse(time), (more.days ?: DayOfWeek.values() as Set) as Set,
                more.on, (more.skip ?: []).collect { LocalDate.parse(it) } as Set)
    }

    static ClockRule clock(rule) {
        rule instanceof Integer ? new ClockRule(null, rule) : new ClockRule(rule, null)
    }

    static Held held(rule, List<Alarm> alarms, int drift = 0) {
        new Held(7, '4.2.0', drift, alarms, clock(rule), [], null, null)
    }

    static List<Outcome> judge(String evening, String zone, List<Alarm> wish, Held held) {
        Night.of(LocalDate.parse(evening)).judge(new Wish(ZoneId.of(zone), wish), held)
    }

    def "#zone #time on #evening with device clock #rule: #verdict"() {
        when:
        def o = judge(evening, zone, [alarm(time)], held(rule, [alarm(time)]))

        then:
        o.size() == 1
        o[0].verdict() == verdict
        o[0].promised() == Instant.parse(promised)
        o[0].actual() == Instant.parse(actual)

        where:
        evening  | zone               | time    | rule                      || promised               | actual                 | verdict
        ORDINARY | 'America/New_York' | '06:30' | -300                      || '2027-03-12T11:30:00Z' | '2027-03-12T11:30:00Z' | ON_TIME
        SPRING   | 'America/New_York' | '06:30' | -300                      || '2027-03-14T10:30:00Z' | '2027-03-14T11:30:00Z' | LATE
        SPRING   | 'America/New_York' | '06:30' | EAST                      || '2027-03-14T10:30:00Z' | '2027-03-14T10:30:00Z' | ON_TIME
        SPRING   | 'America/New_York' | '02:30' | -300                      || '2027-03-14T07:30:00Z' | '2027-03-14T07:30:00Z' | ON_TIME
        SPRING   | 'America/St_Johns' | '02:30' | 'NST3:30NDT,M3.2.0,M11.1.0' || '2027-03-14T06:00:00Z' | '2027-03-14T06:00:00Z' | ON_TIME
        SPRING   | 'America/Phoenix'  | '06:30' | -420                      || '2027-03-14T13:30:00Z' | '2027-03-14T13:30:00Z' | ON_TIME
        SPRING   | 'America/Phoenix'  | '06:30' | 'MST7MDT,M3.2.0,M11.1.0'  || '2027-03-14T13:30:00Z' | '2027-03-14T12:30:00Z' | EARLY
        AUTUMN   | 'America/New_York' | '06:30' | -240                      || '2027-11-07T11:30:00Z' | '2027-11-07T10:30:00Z' | EARLY
        AUTUMN   | 'America/New_York' | '01:30' | EAST                      || '2027-11-07T05:30:00Z' | '2027-11-07T05:30:00Z' | ON_TIME
    }

    def "a clock #drift s ahead gives #verdict"() {
        expect:
        judge(ORDINARY, 'America/New_York', [alarm('06:30')], held(-300, [alarm('06:30')], drift))*.verdict() == [verdict]

        where:
        drift || verdict
        119   || ON_TIME
        120   || ON_TIME
        121   || EARLY
        660   || EARLY
        -121  || LATE
    }

    def "an old alarm time on the device is judged by when it rings"() {
        expect:
        judge(ORDINARY, 'America/New_York', [alarm('05:15')], held(-300, [alarm('06:30')]))*.verdict() == [LATE]
    }

    def "silence and unwanted rings"() {
        expect:
        judge(SPRING, 'America/New_York', wish, held(EAST, holds))*.verdict() == verdicts

        where:
        wish                                    | holds                              || verdicts
        [alarm('06:30')]                        | []                                 || [SILENT]
        [alarm('06:30')]                        | [alarm('06:30', [on: false])]      || [SILENT]
        [alarm('06:30', [skip: ['2027-03-14']])] | [alarm('06:30')]                  || [UNWANTED]
        [alarm('06:30', [on: false])]           | [alarm('06:30')]                   || [UNWANTED]
        [alarm('06:30', [days: [DayOfWeek.MONDAY]])] | [alarm('06:30', [days: [DayOfWeek.MONDAY]])] || []
        [alarm('06:30'), alarm('08:00', [id: 'a2'])] | [alarm('06:30')]              || [ON_TIME, SILENT]
    }

    def "a stale weekday alarm does not matter on a Sunday"() {
        given:
        def weekdays = [days: [DayOfWeek.MONDAY, DayOfWeek.FRIDAY], id: 'work']

        expect:
        judge(SPRING, 'America/New_York', [alarm('08:00'), alarm('05:00', weekdays)],
                held(EAST, [alarm('08:00'), alarm('07:00', weekdays)]))*.verdict() == [ON_TIME]
    }

    def "exact ring times replace the recurring rule until they run out"() {
        given:
        def wish = new Wish(ZoneId.of('America/New_York'), [alarm('06:30')])
        def until = Instant.parse('2027-03-15T00:00:00Z')
        def held = new Held(8, '3.6.2', 0, [alarm('06:30')], clock(-300),
                [new RingAt('a1', Instant.parse('2027-03-14T10:30:00Z'))], null, until)

        expect: 'right on the night of the change'
        Night.of(LocalDate.parse('2027-03-13')).judge(wish, held)*.verdict() == [ON_TIME]

        and: 'wrong again the night after, because the fixed offset is back in charge'
        Night.of(LocalDate.parse('2027-03-14')).judge(wish, held)*.verdict() == [LATE]
    }

    def "a list of exact ring times says nothing about the nights before it starts"() {
        given: 'a list sent on Saturday evening, for a device that is right on Thursday night'
        def wish = new Wish(ZoneId.of('America/New_York'), [alarm('06:30')])
        def held = new Held(8, '3.6.2', 0, [alarm('06:30')], clock(-300), [new RingAt('a1', Instant.parse('2027-03-14T10:30:00Z'))],
                Instant.parse('2027-03-14T04:00:00Z'), Instant.parse('2027-03-17T04:00:00Z'))

        expect:
        Night.of(LocalDate.parse(ORDINARY)).judge(wish, held)*.actual() == [Instant.parse('2027-03-12T11:30:00Z')]
        Night.of(LocalDate.parse(SPRING)).judge(wish, held)*.actual() == [Instant.parse('2027-03-14T10:30:00Z')]
    }

    def "#what is refused"() {
        when:
        make()

        then:
        def e = thrown(BadInput)
        e.message.contains(why)

        where:
        what                    | make                                                                                   || why
        'an empty alarm'        | { Alarm.checked([null]) }                                                              || 'empty'
        'too many skipped days' | { alarm('06:30', [skip: (0..30).collect { LocalDate.parse('2027-03-01').plusDays(it).toString() }]) } || '30'
        'a version that would overflow' | { new Held(Integer.MAX_VALUE, '4.2.0', 0, [], clock(-300), [], null, null) }   || 'version'
    }
}
