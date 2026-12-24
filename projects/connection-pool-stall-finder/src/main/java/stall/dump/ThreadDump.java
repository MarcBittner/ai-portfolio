package stall.dump;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Splits the text that jstack, jcmd Thread.print or kill -3 writes into threads. */
public record ThreadDump(List<JThread> threads) {

  /** Frames are "class.method(File.java:12)", without the module name; the newest call comes first. */
  public record JThread(String name, String state, List<String> frames, List<String> locked, String wants) {}

  private static final Pattern HEAD = Pattern.compile("^\"(.*)\"(?:\\s.*)?$");
  private static final Pattern STATE = Pattern.compile("^\\s*java\\.lang\\.Thread\\.State: (\\S+)");
  private static final Pattern FRAME = Pattern.compile("^\\s*at (.+)$");
  private static final Pattern LOCK = Pattern.compile("^\\s*- (locked|waiting to lock|parking to wait for|waiting on)\\s+<([^>]+)>");
  // "app//", "java.base@17.0.9/" and the module name inside the brackets
  private static final Pattern LOADER = Pattern.compile("^(?:[\\w.-]*//|[\\w.-]+(?:@[\\w.+-]+)?/)+(?=[\\w$.]+\\()");
  private static final Pattern MODULE = Pattern.compile("\\([\\w.]+@[\\w.+-]+/");

  public static ThreadDump parse(String text) {
    List<JThread> out = new ArrayList<>();
    String name = null;
    String state = "";
    String wants = null;
    List<String> frames = new ArrayList<>();
    List<String> locked = new ArrayList<>();
    for (String line : text.lines().toList()) {
      Matcher m = HEAD.matcher(line);
      if (m.matches()) {
        if (name != null) {
          out.add(new JThread(name, state, frames, locked, wants));
        }
        name = m.group(1);
        state = "";
        wants = null;
        frames = new ArrayList<>();
        locked = new ArrayList<>();
      } else if (name == null) {
        continue;
      } else if ((m = FRAME.matcher(line)).matches()) {
        frames.add(MODULE.matcher(LOADER.matcher(m.group(1).trim()).replaceFirst("")).replaceFirst("("));
      } else if ((m = STATE.matcher(line)).find()) {
        state = m.group(1);
      } else if ((m = LOCK.matcher(line)).find()) {
        if (m.group(1).equals("locked")) {
          locked.add(m.group(2));
        } else if (m.group(1).equals("waiting to lock")) {
          wants = m.group(2);
        }
      }
    }
    if (name != null) {
      out.add(new JThread(name, state, frames, locked, wants));
    }
    return new ThreadDump(out);
  }
}
