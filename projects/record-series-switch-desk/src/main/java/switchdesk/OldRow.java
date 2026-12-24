package switchdesk;

/** One row as the old system keeps it: title bytes in Windows-1252, a two-digit year, a one-letter access code. */
public record OldRow(String id, String series, byte[] title, String yy, String month, String day, boolean about,
                     String code, String fileName, byte[] file, String recordedSha256, byte[] spare, int rev) {}
