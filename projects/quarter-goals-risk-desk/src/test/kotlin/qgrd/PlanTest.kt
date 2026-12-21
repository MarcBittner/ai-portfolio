package qgrd

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class PlanTest {
    @Test fun seedHasOneOverloadedEngineerAndAnUnownedTask() {
        val p = Seed.plan()
        assertEquals(listOf("ben"), p.overloaded().map { it.id })
        assertTrue(p.issues().any { it.id == "owner:t5" })
    }

    @Test fun decisionAddsDaysAndClearsTheBlock() {
        val p = Seed.plan()
        val before = p.confidence(p.goals.first { it.id == "g3" })
        p.decide("d2", "a")
        assertEquals(before + 12, p.confidence(p.goals.first { it.id == "g3" }))
    }

    @Test fun costlyOptionCanOverloadAnOwner() {
        val p = Seed.plan()
        p.decide("d3", "b")
        p.decide("d1", "b")
        assertTrue(p.overloaded().any { it.id == "eli" })
    }

    @Test fun decidingTwiceChangesNothing() {
        val p = Seed.plan()
        p.decide("d1", "a")
        assertEquals("already decided", p.decide("d1", "b"))
    }

    @Test fun resolvingOverloadMovesWorkToSomeoneWithRoom() {
        val p = Seed.plan()
        p.resolve("load:ben")
        assertTrue(p.overloaded().isEmpty())
    }

    @Test fun resolveSaysSoWhenNobodyHasRoom() {
        val p = Seed.plan()
        p.tasks.first { it.id == "t5" }.days = 40
        assertTrue(p.resolve("owner:t5").startsWith("No one has room"))
        assertTrue(p.issues().any { it.id == "owner:t5" })
    }

    @Test fun missingAlertIsAnIssueUntilAdded() {
        val p = Seed.plan()
        assertTrue(p.issues().any { it.id == "alert:g2" })
        p.resolve("alert:g2")
        assertFalse(p.issues().any { it.id == "alert:g2" })
    }

    @Test fun inventedNumbersAreFound() {
        assertEquals(listOf("99"), inventedNumbers("Goal at 99 percent, 3 open", "3 open decisions"))
    }

    @Test fun briefNamesTheWeakestGoalFromThePlan() {
        val p = Seed.plan()
        val worst = p.goals.minByOrNull { p.confidence(it) }!!
        assertTrue(p.brief().contains(worst.title))
        assertTrue(inventedNumbers(p.brief(), p.facts()).isEmpty())
    }
}
