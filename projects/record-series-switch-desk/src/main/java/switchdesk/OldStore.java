package switchdesk;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;

final class OldStore extends Store {
    private static final String COLUMNS = "REC_ID, SERIES_CD, TITLE_TX, YR, MO, DY, CIRCA_IND, ACCESS_CD, FILE_NM, FILE_IMG, SHA256_TX, SPARE_IMG, REV_NO";

    private volatile boolean takesEdits = true;

    OldStore() {
        super("""
            CREATE TABLE HOLDING (
              REC_ID VARCHAR(10) PRIMARY KEY, SERIES_CD CHAR(2) NOT NULL, TITLE_TX VARBINARY(120) NOT NULL,
              YR CHAR(2) NOT NULL, MO VARCHAR(2) NOT NULL, DY VARCHAR(2) NOT NULL, CIRCA_IND BOOLEAN NOT NULL,
              ACCESS_CD CHAR(1) NOT NULL, FILE_NM VARCHAR(40) NOT NULL, FILE_IMG VARBINARY(4000) NOT NULL,
              SHA256_TX CHAR(64) NOT NULL, SPARE_IMG VARBINARY(4000), REV_NO INT NOT NULL);
            CREATE INDEX HOLDING_SERIES ON HOLDING (SERIES_CD, REC_ID)
            """);
    }

    private static OldRow map(ResultSet rs, int n) throws SQLException {
        return new OldRow(rs.getString(1), rs.getString(2), rs.getBytes(3), rs.getString(4), rs.getString(5), rs.getString(6),
            rs.getBoolean(7), rs.getString(8), rs.getString(9), rs.getBytes(10), rs.getString(11), rs.getBytes(12), rs.getInt(13));
    }

    void insert(OldRow r) {
        sql.sql("INSERT INTO HOLDING (" + COLUMNS + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)")
            .params(java.util.Arrays.asList(r.id(), r.series(), r.title(), r.yy(), r.month(), r.day(), r.about(), r.code(),
                r.fileName(), r.file(), r.recordedSha256(), r.spare(), r.rev())).update();
    }

    List<OldRow> rows(String series) {
        return sql.sql("SELECT " + COLUMNS + " FROM HOLDING WHERE SERIES_CD = ? ORDER BY REC_ID").param(series).query(OldStore::map).list();
    }

    List<OldRow> batch(String series, String fromId, int size) {
        return sql.sql("SELECT " + COLUMNS + " FROM HOLDING WHERE SERIES_CD = ? AND REC_ID >= ? ORDER BY REC_ID LIMIT ?")
            .params(series, fromId, size).query(OldStore::map).list();
    }

    Optional<OldRow> row(String id) {
        return sql.sql("SELECT " + COLUMNS + " FROM HOLDING WHERE REC_ID = ?").param(id).query(OldStore::map).optional();
    }

    boolean takesEdits() {
        return takesEdits;
    }

    void takesEdits(boolean on) {
        takesEdits = on;
    }

    /** @return false when somebody else changed the row since {@code expectedRev} */
    boolean write(String id, int expectedRev, byte[] title, OldSystem.StoredDate date, String code, int rev) {
        return sql.sql("UPDATE HOLDING SET TITLE_TX = ?, YR = ?, MO = ?, DY = ?, CIRCA_IND = ?, ACCESS_CD = ?, REV_NO = ? WHERE REC_ID = ? AND REV_NO = ?")
            .params(title, date.yy(), date.month(), date.day(), date.about(), code, rev, id, expectedRev).update() == 1;
    }
}
