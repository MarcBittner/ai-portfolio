using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using PumpHistory;
using Xunit;

public sealed class ApiTests : IAsyncLifetime
{
    readonly string _raw = Path.Combine(Path.GetTempPath(), $"raw-{Guid.NewGuid():N}.db");
    readonly WebApplicationFactory<Program> _app;
    HttpClient _http = null!;
    UploadService _uploads = null!;

    public ApiTests() => _app = new WebApplicationFactory<Program>().WithWebHostBuilder(b =>
        b.UseSetting("Worker", "off").UseSetting("RawStorePath", _raw));

    public async Task InitializeAsync()
    {
        _http = _app.CreateClient();
        _uploads = _app.Services.GetRequiredService<UploadService>();
        await _uploads.Reset();
    }

    public async Task DisposeAsync()
    {
        await _app.DisposeAsync();
        File.Delete(_raw);
    }

    async Task<UploadStatus> Send(string scenario)
    {
        var res = await _http.PostAsync($"/api/demo/upload?patient=patient-101&scenario={scenario}", null);
        Assert.Equal(HttpStatusCode.Accepted, res.StatusCode);
        while (await _uploads.ProcessNext()) { }
        return (await _http.GetFromJsonAsync<UploadStatus>(res.Headers.Location))!;
    }

    Task<Report?> Report() => _http.GetFromJsonAsync<Report>("/api/patients/patient-101/report");

    [Fact, Trait("req", "REQ-01")]
    public async Task UploadingTheSameHistoryTwiceStoresItOnce()
    {
        var first = await Send("normal");
        var second = await Send("normal");
        Assert.Equal(("processed", first.Events, 0), (first.Status, first.Inserted, first.Duplicates));
        Assert.Equal(("processed", 0, first.Events), (second.Status, second.Inserted, second.Duplicates));
        Assert.Equal(288, (await Report())!.Summary.Readings);
    }

    [Fact, Trait("req", "REQ-02")]
    public async Task ADifferentValueForAStoredRecordIsFlaggedAndNotOverwritten()
    {
        await Send("normal");
        var before = (await Report())!.LastDay[0].Mgdl;
        var changed = await Send("conflict");
        Assert.Equal(("needs_review", 1), (changed.Status, changed.Conflicts));
        Assert.Equal(before, (await Report())!.LastDay[0].Mgdl);
    }

    [Fact, Trait("req", "REQ-04")]
    public async Task ADeadLetteredBatchStoresNothingAndReplaysAfterTheFix()
    {
        var failed = await Send("new-firmware");
        Assert.Equal(("dead_letter", 0), (failed.Status, failed.Inserted));
        Assert.Equal(0, (await Report())!.Summary.Readings);

        await _http.PostAsync("/api/demo/parser", null);
        Assert.Equal(HttpStatusCode.Accepted, (await _http.PostAsync($"/api/uploads/{failed.Id}/replay", null)).StatusCode);
        while (await _uploads.ProcessNext()) { }
        var fixedUp = (await _http.GetFromJsonAsync<UploadStatus>($"/api/uploads/{failed.Id}"))!;
        Assert.Equal(("processed", failed.Events, 2), (fixedUp.Status, fixedUp.Inserted, fixedUp.Attempts));
    }

    [Fact, Trait("req", "REQ-05")]
    public async Task AMissingBlockIsReportedAndClosedByAFullUpload()
    {
        await Send("gap");
        var gap = Assert.Single((await Report())!.Gaps);
        Assert.Equal(60, gap.Missing);
        await Send("normal");
        Assert.Empty((await Report())!.Gaps);
    }

    [Fact, Trait("req", "REQ-08")]
    public async Task MalformedRequestsGetAProblemResponse()
    {
        var res = await _http.PostAsJsonAsync("/api/uploads", new { deviceSerial = "x", patientId = "patient-101", events = Array.Empty<object>() });
        Assert.Equal(HttpStatusCode.BadRequest, res.StatusCode);
        Assert.Contains("deviceSerial", await res.Content.ReadAsStringAsync());
        Assert.Equal(HttpStatusCode.Conflict, (await _http.PostAsync($"/api/uploads/{Guid.NewGuid()}/replay", null)).StatusCode);
    }
}
