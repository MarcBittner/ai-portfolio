package blindspots.worker;

import java.util.Set;
import java.util.TreeSet;

/** Line numbers of the new text that are not in the old one (longest common subsequence). */
final class LineDiff {
    private LineDiff() {}

    static Set<Integer> changed(String before, String after) {
        String[] a = before.isBlank() ? new String[0] : lines(before);
        String[] b = lines(after);
        int[][] common = new int[a.length + 1][b.length + 1];
        for (int i = a.length - 1; i >= 0; i--) {
            for (int j = b.length - 1; j >= 0; j--) {
                common[i][j] = a[i].equals(b[j]) ? common[i + 1][j + 1] + 1 : Math.max(common[i + 1][j], common[i][j + 1]);
            }
        }
        Set<Integer> changed = new TreeSet<>();
        int i = 0;
        for (int j = 0; j < b.length; ) {
            if (i < a.length && a[i].equals(b[j])) {
                i++;
                j++;
            } else if (i < a.length && common[i + 1][j] >= common[i][j + 1]) {
                i++;
            } else {
                changed.add(++j);
            }
        }
        return changed;
    }

    private static String[] lines(String text) {
        String[] lines = text.split("\n");
        for (int i = 0; i < lines.length; i++) {
            lines[i] = lines[i].stripTrailing();
        }
        return lines;
    }
}
