package stall.lab;

import java.util.Arrays;

/** The versions of the order service that can be put under load. */
public enum Version {
  INSIDE, OUTSIDE, COMPARED, AUDIT_NEW, AUDIT_JOINED, AUDIT_AFTER;

  public String key() {
    return name().toLowerCase().replace('_', '-');
  }

  public boolean audits() {
    return name().startsWith("AUDIT");
  }

  public static Version of(String key) {
    return Arrays.stream(values()).filter(v -> v.key().equals(key)).findFirst()
        .orElseThrow(() -> new IllegalArgumentException("There is no such version of the service."));
  }
}
