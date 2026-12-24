package switchdesk;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class Hash {
    private Hash() {}

    static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Remembers arrays by identity. Only for a run in which nobody writes to them. */
    static final class Memo {
        private final java.util.Map<byte[], String> known = new java.util.IdentityHashMap<>();

        String sha256(byte[] bytes) {
            return known.computeIfAbsent(bytes, Hash::sha256);
        }
    }

    static String brief(String sha256) {
        return "SHA-256 " + sha256.substring(0, 8).toLowerCase() + "…";
    }
}
