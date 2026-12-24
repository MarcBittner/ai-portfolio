package drift

import drift.rule.Held
import drift.rule.NextRing
import drift.rule.Routine
import drift.rule.Verdict
import spock.lang.Specification

import java.time.Instant
import java.time.LocalTime
import java.time.ZoneId

import static drift.rule.Verdict.Kind.*
import static drift.Cases.*

/** Expected instants were worked out by hand from the published clock changes of 14 March and 7 November 2027. */
class VerdictSpec extends Specification {

    def "a saved alarm rings at the wall-clock time of its own zone: #why"() {
        expect:
        NextRing.of(routine(wake, days, zone), Instant.parse(now)).orElse(null) == (ring ? Instant.parse(ring) : null)

        where:
        why                               | wake    | days  | zone                  | now                    || ring
        'the night the clocks go forward' | '06:30' | DAILY | 'America/Los_Angeles' | '2027-03-14T05:00:00Z' || '2027-03-14T13:30:00Z'
        'the night before that'           | '06:30' | DAILY | 'America/Los_Angeles' | '2027-03-13T05:00:00Z' || '2027-03-13T14:30:00Z'
        'a zone without clock changes'    | '06:30' | DAILY | 'America/Phoenix'     | '2027-03-14T05:00:00Z' || '2027-03-14T13:30:00Z'
        '02:30 does not exist: at 03:00'  | '02:30' | DAILY | 'America/Los_Angeles' | '2027-03-14T05:00:00Z' || '2027-03-14T10:00:00Z'
        '01:30 comes twice: the first'    | '01:30' | DAILY | 'America/Los_Angeles' | '2027-11-07T04:00:00Z' || '2027-11-07T08:30:00Z'
        '01:30 has rung once already'     | '01:30' | DAILY | 'America/Los_Angeles' | '2027-11-07T08:30:00Z' || '2027-11-08T09:30:00Z'
        'weekdays only, on a Saturday'    | '06:30' | WORK  | 'America/Los_Angeles' | '2027-03-14T05:00:00Z' || '2027-03-15T13:30:00Z'
        'no day chosen'                   | '06:30' | []    | 'America/Los_Angeles' | '2027-03-14T05:00:00Z' || null
    }

    def "an alarm that is off never rings"() {
        expect:
        NextRing.of(routine('06:30', DAILY, LA, false), NIGHT).empty
    }

    def "compares what was saved with what the device will do: #why"() {
        when:
        def v = Verdict.of(routine(saved, days, LA, on), held(devWake, devDays, clock, devOn), NIGHT)

        then:
        v.kind() == kind
        v.minutes() == minutes

        where:
        why                              | saved   | days  | on    | devWake | devDays | devOn | clock || kind     | minutes
        'zone rules on the device'       | '06:30' | DAILY | true  | '06:30' | DAILY   | true  | LA    || RIGHT    | 0
        'fixed offset from before'       | '06:30' | DAILY | true  | '06:30' | DAILY   | true  | -480  || LATE     | 60
        'fixed offset already moved'     | '06:30' | DAILY | true  | '06:30' | DAILY   | true  | -420  || RIGHT    | 0
        'rings before the change'        | '23:30' | DAILY | true  | '23:30' | DAILY   | true  | -480  || RIGHT    | 0
        'old time still held'            | '05:15' | DAILY | true  | '06:45' | DAILY   | true  | LA    || LATE     | 90
        'older, earlier time held'       | '06:30' | DAILY | true  | '05:50' | DAILY   | true  | LA    || EARLY    | 40
        'device switched off'            | '06:30' | DAILY | true  | '06:30' | DAILY   | false | LA    || SILENT   | 0
        'device never got Sunday'        | '06:30' | DAILY | true  | '06:30' | WORK    | true  | LA    || SILENT   | 0
        'customer turned it off'         | '06:30' | DAILY | false | '06:30' | DAILY   | true  | LA    || UNWANTED | 0
        'extra day held by the device'   | '06:30' | WORK  | true  | '06:30' | DAILY   | true  | LA    || UNWANTED | 0
        'both off'                       | '06:30' | DAILY | false | '06:30' | DAILY   | false | LA    || RIGHT    | 0
    }
}
