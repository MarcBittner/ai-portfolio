package switchdesk;

public record NewRow(String id, String series, String title, String date, String access, String fileName, byte[] file,
                     String note, int rev) {
    boolean sameContent(NewRow other) {
        return title.equals(other.title) && date.equals(other.date) && access.equals(other.access)
            && fileName.equals(other.fileName) && java.util.Arrays.equals(file, other.file)
            && java.util.Objects.equals(note, other.note) && rev == other.rev;
    }
}
