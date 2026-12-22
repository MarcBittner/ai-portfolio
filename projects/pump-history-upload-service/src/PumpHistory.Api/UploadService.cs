using Npgsql;

namespace PumpHistory;

public record UploadStatus(Guid Id, string DeviceSerial, string PatientId, DateTimeOffset ReceivedAt, string Status,
    int Events, int Inserted, int Duplicates, int Conflicts, string? Error, int? ParserVersion, int Attempts);

public record Point(DateTimeOffset At, double Mgdl);

public record Report(string PatientId, TimeInRange Summary, IReadOnlyList<Gap> Gaps, IReadOnlyList<Point> LastDay,
    double BolusUnits, int Alarms);

public sealed class UploadService(NpgsqlDataSource db, IRawStore raw, TimeProvider clock)
{
    public const int MaxStoredUploads = 100;
    public int ParserVersion { get; set; } = 1;

    public async Task Init()
    {
        await using var cmd = db.CreateCommand(Database.Schema);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task Reset()
    {
        await using var cmd = db.CreateCommand("truncate uploads, pump_events");
        await cmd.ExecuteNonQueryAsync();
        raw.Clear();
        ParserVersion = 1;
    }

    public async Task<bool> Full()
    {
        await using var cmd = db.CreateCommand("select count(*) from uploads");
        return (long)(await cmd.ExecuteScalarAsync())! >= MaxStoredUploads;
    }

    public async Task<Guid> Enqueue(Upload upload)
    {
        var id = Guid.NewGuid();
        // The document is written first: a queued row must always have a body to process.
        raw.Put(id, upload);
        await using var cmd = db.CreateCommand("insert into uploads(id, device_serial, patient_id, events) values ($1, $2, $3, $4)");
        Add(cmd, id, upload.DeviceSerial, upload.PatientId, upload.Events.Count);
        await cmd.ExecuteNonQueryAsync();
        return id;
    }

    public async Task<bool> Replay(Guid id)
    {
        await using var cmd = db.CreateCommand("update uploads set status = 'queued', error = null where id = $1 and status = 'dead_letter'");
        Add(cmd, id);
        return await cmd.ExecuteNonQueryAsync() == 1;
    }

    // One queued batch per call. SKIP LOCKED lets replicas share the queue; the NOT EXISTS clause
    // keeps one pump's batches in arrival order.
    public async Task<bool> ProcessNext()
    {
        await using var conn = await db.OpenConnectionAsync();
        await using var tx = await conn.BeginTransactionAsync();
        Guid id;
        await using (var claim = new NpgsqlCommand("""
            select id from uploads u where status = 'queued'
              and not exists (select 1 from uploads e where e.status = 'queued' and e.device_serial = u.device_serial and e.n < u.n)
            order by n for update skip locked limit 1
            """, conn, tx))
        {
            if (await claim.ExecuteScalarAsync() is not Guid found) return false;
            id = found;
        }

        var upload = raw.Get(id);
        var parsed = upload is null ? new Parsed([], "raw document is missing") : Rules.Parse(upload, ParserVersion, clock.GetUtcNow());
        int inserted = 0, duplicates = 0, conflicts = 0;
        foreach (var e in parsed.Events)
        {
            await using var insert = new NpgsqlCommand("""
                insert into pump_events(device_serial, seq, patient_id, type, at, value, upload_id)
                values ($1, $2, $3, $4, $5, $6, $7) on conflict (device_serial, seq) do nothing
                """, conn, tx);
            Add(insert, upload!.DeviceSerial, e.Seq, upload.PatientId, e.Type, e.At, e.Value, id);
            if (await insert.ExecuteNonQueryAsync() == 1) { inserted++; continue; }
            await using var same = new NpgsqlCommand(
                "select patient_id = $3 and type = $4 and at = $5 and value = $6 from pump_events where device_serial = $1 and seq = $2", conn, tx);
            Add(same, upload.DeviceSerial, e.Seq, upload.PatientId, e.Type, e.At, e.Value);
            if ((bool)(await same.ExecuteScalarAsync())!) duplicates++; else conflicts++;
        }

        await using (var done = new NpgsqlCommand("""
            update uploads set status = $2, inserted = $3, duplicates = $4, conflicts = $5, error = $6,
              parser_version = $7, attempts = attempts + 1 where id = $1
            """, conn, tx))
        {
            var status = parsed.Error is not null ? "dead_letter" : conflicts > 0 ? "needs_review" : "processed";
            Add(done, id, status, inserted, duplicates, conflicts, (object?)parsed.Error ?? DBNull.Value, ParserVersion);
            await done.ExecuteNonQueryAsync();
        }
        await tx.CommitAsync();
        return true;
    }

    public async Task<IReadOnlyList<UploadStatus>> Uploads(Guid? id = null)
    {
        await using var cmd = db.CreateCommand("""
            select id, device_serial, patient_id, received_at, status, events, inserted, duplicates, conflicts, error, parser_version, attempts
            from uploads
            """ + (id is null ? " order by n desc limit 25" : " where id = $1"));
        if (id is not null) Add(cmd, id.Value);
        await using var r = await cmd.ExecuteReaderAsync();
        var list = new List<UploadStatus>();
        while (await r.ReadAsync())
            list.Add(new(r.GetGuid(0), r.GetString(1), r.GetString(2), r.GetFieldValue<DateTimeOffset>(3), r.GetString(4),
                r.GetInt32(5), r.GetInt32(6), r.GetInt32(7), r.GetInt32(8), r.IsDBNull(9) ? null : r.GetString(9),
                r.IsDBNull(10) ? null : r.GetInt32(10), r.GetInt32(11)));
        return list;
    }

    public async Task<Report> Report(string patientId)
    {
        var readings = new List<(DateTimeOffset At, double Mgdl)>();
        await using (var cmd = db.CreateCommand("select at, value from pump_events where patient_id = $1 and type = 'cgm' order by at"))
        {
            Add(cmd, patientId);
            await using var r = await cmd.ExecuteReaderAsync();
            while (await r.ReadAsync()) readings.Add((r.GetFieldValue<DateTimeOffset>(0), r.GetDouble(1)));
        }

        var gaps = new List<Gap>();
        await using (var cmd = db.CreateCommand("""
            select seq + 1, next_seq - 1, at, next_at from (
              select seq, at, lead(seq) over w as next_seq, lead(at) over w as next_at
              from pump_events where patient_id = $1 window w as (partition by device_serial order by seq)) s
            where next_seq > seq + 1 order by seq
            """))
        {
            Add(cmd, patientId);
            await using var r = await cmd.ExecuteReaderAsync();
            while (await r.ReadAsync())
                gaps.Add(new(r.GetInt64(0), r.GetInt64(1), r.GetFieldValue<DateTimeOffset>(2), r.GetFieldValue<DateTimeOffset>(3)));
        }

        double bolus;
        int alarms;
        await using (var cmd = db.CreateCommand(
            "select coalesce(sum(value) filter (where type = 'bolus'), 0), count(*) filter (where type = 'alarm') from pump_events where patient_id = $1"))
        {
            Add(cmd, patientId);
            await using var r = await cmd.ExecuteReaderAsync();
            await r.ReadAsync();
            bolus = Math.Round(r.GetDouble(0), 2);
            alarms = (int)r.GetInt64(1);
        }

        var last = readings.Count == 0 ? default : readings[^1].At;
        var day = readings.Where(x => x.At > last.AddHours(-24)).Select(x => new Point(x.At, x.Mgdl)).ToList();
        return new(patientId, Rules.Summarise(readings), gaps, day, bolus, alarms);
    }

    static void Add(NpgsqlCommand cmd, params object[] values)
    {
        foreach (var v in values) cmd.Parameters.Add(new NpgsqlParameter { Value = v });
    }
}

public sealed class Worker(UploadService uploads, ILogger<Worker> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stop)
    {
        while (!stop.IsCancellationRequested)
        {
            try
            {
                if (await uploads.ProcessNext()) continue;
            }
            catch (Exception e) when (e is not OperationCanceledException)
            {
                log.LogError(e, "upload processing failed; the batch stays queued");
            }
            await Task.Delay(300, stop);
        }
    }
}
