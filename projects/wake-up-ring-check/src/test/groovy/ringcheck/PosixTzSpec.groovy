package ringcheck

import ringcheck.core.BadInput
import ringcheck.core.ClockRule
import ringcheck.core.PosixTz
import spock.lang.Specification

import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId

class PosixTzSpec extends Specification {
    static final NOW = Instant.parse('2027-03-14T04:00:00Z')

    def "the string for #zone is #tz"() {
        expect:
        PosixTz.of(ZoneId.of(zone), NOW).toString() == tz

        where:
        zone                  || tz
        'America/New_York'    || 'EST5EDT,M3.2.0,M11.1.0'
        'America/Phoenix'     || 'MST7'
        'America/St_Johns'    || 'NST3:30NDT,M3.2.0,M11.1.0'
        'Europe/London'       || 'GMT0BST,M3.5.0/1,M10.5.0'
        'Australia/Sydney'    || 'AEST-10AEDT,M10.1.0,M4.1.0/3'
        'Asia/Kathmandu'      || 'NPT-5:45'
        'Etc/GMT+3'           || '<-03>3'
    }

    def "a parsed string agrees with the time zone database every six hours for a year"() {
        given:
        def rule = PosixTz.parse(tz)
        def rules = ZoneId.of(zone).rules

        expect:
        (0..<(365 * 4)).every {
            def at = NOW.plusSeconds(it * 21600L)
            rule.offsetAt(at) == rules.getOffset(at)
        }

        where:
        zone               | tz
        'America/New_York' | 'EST5EDT,M3.2.0,M11.1.0'
        'America/New_York' | '<-05>5<-04>4,M3.2.0/2,M11.1.0/2'
        'America/St_Johns' | 'NST3:30NDT,M3.2.0,M11.1.0'
        'Europe/London'    | 'GMT0BST,M3.5.0/1,M10.5.0'
        'Australia/Sydney' | 'AEST-10AEDT,M10.1.0,M4.1.0/3'
    }

    def "wall time #wall in New York is #utc"() {
        expect:
        PosixTz.parse('EST5EDT,M3.2.0,M11.1.0').instant(LocalDateTime.parse(wall)) == Instant.parse(utc)

        where:
        wall               || utc
        '2027-03-14T01:30' || '2027-03-14T06:30:00Z'
        '2027-03-14T02:30' || '2027-03-14T07:30:00Z' // does not exist, moves on by the hour
        '2027-03-14T03:30' || '2027-03-14T07:30:00Z'
        '2027-11-07T01:30' || '2027-11-07T05:30:00Z' // happens twice, the first one counts
        '2027-11-07T02:30' || '2027-11-07T07:30:00Z'
    }

    def "#tz is refused"() {
        when:
        new ClockRule(tz, null)

        then:
        thrown(BadInput)

        where:
        tz << ['', 'EST', 'EST5EDT', 'EST5EDT,M3.2.0', 'EST5EDT,M13.2.0,M11.1.0', 'EST5EDT,J60,J300', 'EST99', 'America/New_York', 'E5']
    }
}
