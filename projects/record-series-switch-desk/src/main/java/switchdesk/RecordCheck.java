package switchdesk;

import java.util.ArrayList;
import java.util.List;

/** Compares one record of the sample systems. Unlike an export, it can open the file and look for older damage. */
final class RecordCheck {
    private RecordCheck() {}

    static List<Difference> differences(OldRow was, NewRow now, Series series, Decision decision, int thisYear) {
        return differences(was, now, series, decision, thisYear, new Hash.Memo());
    }

    static List<Difference> differences(OldRow was, NewRow now, Series series, Decision decision, int thisYear, Hash.Memo hash) {
        var oldAnswer = OldSystem.answer(was, series, thisYear);
        var newAnswer = NewSystem.answer(now, thisYear, hash.sha256(now.file()));
        var found = new ArrayList<>(Compare.described(oldAnswer, newAnswer));
        String recorded = was.recordedSha256();
        if (newAnswer.sha256().equals(recorded)) return found;

        String held = hash.sha256(was.file());
        boolean damagedBefore = !held.equals(recorded);
        if (damagedBefore && decision != Decision.CARRY_DAMAGED) {
            boolean spareIsGood = was.spare() != null && hash.sha256(was.spare()).equals(recorded);
            found.add(new Difference(was.id(), Cause.FILE_DAMAGED, Hash.brief(recorded) + " on arrival",
                Hash.brief(held) + " today, spare copy " + (spareIsGood ? "matches" : "is damaged too")));
        }
        if (!newAnswer.sha256().equals(held)) {
            found.add(new Difference(was.id(), Cause.FILE, Hash.brief(recorded), Hash.brief(newAnswer.sha256())));
        }
        return found;
    }

    static boolean carriesAcceptedDamage(OldRow was, Decision decision) {
        return decision == Decision.CARRY_DAMAGED && !Hash.sha256(was.file()).equals(was.recordedSha256());
    }
}
