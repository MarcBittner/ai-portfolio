package outagereview;

import java.util.ArrayList;
import java.util.List;

/** A unified diff of the three files, ready for {@code git apply}. */
final class Diff {
    private static final int CONTEXT = 2;

    static String of(Files3 before, Files3 after) {
        return file(Files3.FIRMWARE, before.firmware(), after.firmware())
                + file(Files3.TERRAFORM, before.terraform(), after.terraform())
                + file(Files3.SQL, before.sql(), after.sql());
    }

    static String file(String name, String before, String after) {
        if (before.equals(after)) return "";
        List<String> a = lines(before);
        List<String> b = lines(after);
        short[][] common = new short[a.size() + 1][b.size() + 1];
        for (int i = a.size() - 1; i >= 0; i--) {
            for (int j = b.size() - 1; j >= 0; j--) {
                common[i][j] = (short) (a.get(i).equals(b.get(j)) ? common[i + 1][j + 1] + 1 : Math.max(common[i + 1][j], common[i][j + 1]));
            }
        }
        List<String> script = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < a.size() || j < b.size()) {
            if (i < a.size() && j < b.size() && a.get(i).equals(b.get(j))) {
                script.add(" " + a.get(i++));
                j++;
            } else if (i < a.size() && (j == b.size() || common[i + 1][j] >= common[i][j + 1])) {
                script.add("-" + a.get(i++));
            } else {
                script.add("+" + b.get(j++));
            }
        }
        return "--- a/" + name + "\n+++ b/" + name + "\n" + hunks(script);
    }

    private static String hunks(List<String> script) {
        StringBuilder out = new StringBuilder();
        int oldLine = 1;
        int newLine = 1;
        int k = 0;
        while (k < script.size()) {
            int first = k;
            while (first < script.size() && script.get(first).startsWith(" ")) first++;
            if (first == script.size()) break;
            int from = Math.max(k, first - CONTEXT);
            oldLine += from - k;
            newLine += from - k;
            int last = first;
            for (int m = first; m < script.size() && m - last <= 2 * CONTEXT; m++) if (!script.get(m).startsWith(" ")) last = m;
            int to = Math.min(script.size(), last + CONTEXT + 1);
            List<String> hunk = script.subList(from, to);
            int oldCount = (int) hunk.stream().filter(l -> !l.startsWith("+")).count();
            int newCount = (int) hunk.stream().filter(l -> !l.startsWith("-")).count();
            out.append("@@ -").append(oldLine).append(',').append(oldCount).append(" +").append(newLine).append(',').append(newCount).append(" @@\n");
            hunk.forEach(l -> out.append(l.endsWith(NO_NEWLINE) ? l.substring(0, l.length() - 1) + "\n\\ No newline at end of file" : l).append('\n'));
            oldLine += oldCount;
            newLine += newCount;
            k = to;
        }
        return out.toString();
    }

    private static final String NO_NEWLINE = "\u0000";

    /** A last line without a newline is a different line for git, so it is marked. */
    private static List<String> lines(String text) {
        List<String> out = new ArrayList<>(List.of(text.split("\n", -1)));
        String last = out.remove(out.size() - 1);
        if (!last.isEmpty()) out.add(last + NO_NEWLINE);
        return out;
    }

    private Diff() {}
}
