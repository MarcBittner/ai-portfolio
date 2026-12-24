package drift

import drift.rule.RepairPlan
import drift.rule.Situation
import spock.lang.Specification

import java.time.Instant

import static drift.Cases.*
import static drift.rule.RepairPlan.Action.*
import static drift.rule.RepairPlan.Cause.*

class RepairPlanSpec extends Specification {

    static Situation at(Map o) {
        new Situation(o.saved, o.rev ?: 7L, o.held, o.high ?: o.held.revision(), o.online == null ? true : o.online,
            o.now ? Instant.parse(o.now as String) : NIGHT, o.conflict ?: false)
    }

    def "a device with one fixed offset gets the offset that is right when it rings, not the one that is right now"() {
        when:
        def p = RepairPlan.of(at(saved: routine('06:30'), held: held('06:30', DAILY, -480)))

        then:
        p.cause() == CLOCK_CHANGE
        p.action() == SEND
        p.message().utcOffsetMinutes() == -420
        p.message().zone() == null
        p.after().kind().name() == 'RIGHT'
        p.notes().any { it.contains('clock face') && it.contains('60 min ahead') }
    }

    def "an alarm due before the change keeps the old offset"() {
        when:
        def p = RepairPlan.of(at(saved: routine('23:30'), held: held('22:00', DAILY, -480, true, 6)))

        then:
        p.message().utcOffsetMinutes() == -480
        p.after().kind().name() == 'RIGHT'
        p.notes().any { it.contains('again') }
    }

    def "02:30 does not exist that night, and the plan still lands on 03:00"() {
        when:
        def p = RepairPlan.of(at(saved: routine('02:30'), held: held('02:30', DAILY, -480)))

        then:
        p.action() == SEND
        p.after().kind().name() == 'RIGHT'
        p.message().utcOffsetMinutes() == -450
    }

    def "in autumn the new offset waits, because sent too soon it rings a second time today"() {
        given: 'Saturday 6 November 06:45 Pacific; the 06:30 alarm has just rung'
        def early = at(saved: routine('06:30'), held: held('06:30', DAILY, -420), now: '2027-11-06T13:45:00Z')

        when:
        def p = RepairPlan.of(early)

        then: 'Sunday 06:30 PST is 14:30Z, so nothing may be sent before Saturday 14:30Z'
        p.action() == WAIT
        p.notBefore() == Instant.parse('2027-11-06T14:30:00Z')

        when: 'that moment has passed'
        p = RepairPlan.of(at(saved: routine('06:30'), held: held('06:30', DAILY, -420), now: '2027-11-06T14:30:00Z'))

        then:
        p.action() == SEND
        p.message().utcOffsetMinutes() == -480
        p.after().kind().name() == 'RIGHT'
    }

    def "names the cause from the evidence: #cause"() {
        when:
        def p = RepairPlan.of(at(saved: saved, held: h, high: high, online: online, conflict: conflict))

        then:
        p.cause() == cause
        p.action() == action

        where:
        saved            | h                                          | high | online | conflict || cause         | action
        routine('05:15') | held('06:45', DAILY, LA, true, 6)          | 6    | true   | false    || NOT_CONFIRMED | SEND
        routine('05:15') | held('06:45', DAILY, LA, true, 6)          | 6    | false  | false    || OFFLINE       | WARN
        routine('06:00') | held('06:00', DAILY, LA, true, 6)          | 6    | false  | false    || OFFLINE       | WAIT
        routine('06:00') | held('04:30', DAILY, LA, true, 6)          | 7    | true   | false    || ROLLED_BACK   | SEND
        routine('06:00') | held('06:00', WORK, LA, true, 7)           | 7    | true   | false    || HALF_APPLIED  | SEND
        routine('06:00') | held('06:00', DAILY, -480, true, 7)        | 7    | false  | false    || CLOCK_CHANGE  | WARN
        routine('06:00') | held('06:00', DAILY, -300, true, 7)        | 7    | true   | false    || WRONG_ZONE    | SEND
        routine('06:00') | held('07:00', DAILY, LA, true, 6)          | 6    | true   | true     || BOTH_CHANGED  | DECIDE
        routine('06:00') | held('06:00', DAILY, LA, true, 7)          | 7    | true   | false    || NONE          | NOTHING
    }

    def "a device that is behind but still rings right is not a problem tonight"() {
        when:
        def p = RepairPlan.of(at(saved: routine('06:30', DAILY - [java.time.DayOfWeek.WEDNESDAY]), held: held('06:30', DAILY, LA, true, 6)))

        then:
        p.before().kind().name() == 'RIGHT'
        p.cause() == NOT_CONFIRMED
        p.action() == SEND
    }
}
