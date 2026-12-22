using Npgsql;

namespace PumpHistory;

public static class Database
{
    public static NpgsqlDataSource Open(string url)
    {
        if (!url.StartsWith("postgres")) return NpgsqlDataSource.Create(url);
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        return NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
        {
            Host = uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Database = uri.AbsolutePath.TrimStart('/'),
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            MaxPoolSize = 8,
        }.ConnectionString);
    }

    public const string Schema = """
        create table if not exists uploads(
          id uuid primary key, n bigserial, device_serial text not null, patient_id text not null,
          received_at timestamptz not null default now(), status text not null default 'queued',
          events int not null, inserted int not null default 0, duplicates int not null default 0,
          conflicts int not null default 0, error text, parser_version int, attempts int not null default 0);
        create index if not exists uploads_queue on uploads(n) where status = 'queued';
        create table if not exists pump_events(
          device_serial text not null, seq bigint not null, patient_id text not null,
          type text not null, at timestamptz not null, value double precision not null,
          upload_id uuid not null, primary key (device_serial, seq));
        create index if not exists pump_events_patient on pump_events(patient_id, at);
        """;
}
