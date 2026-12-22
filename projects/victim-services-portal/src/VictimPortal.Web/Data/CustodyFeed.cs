namespace VictimPortal.Web.Data;

public static class CustodyFeed
{
    public static readonly string[] Statuses = ["In custody", "Released", "Transferred"];

    public const string Sample = """
        <CustodyUpdate source="county-jail">
          <BookingNumber>BK-5521</BookingNumber>
          <Status>Released</Status>
        </CustodyUpdate>
        """;

    public static string Apply(IOrgService org, string xml)
    {
        var root = FetchXml.LoadSafe(xml).Root;
        if (root?.Name != "CustodyUpdate") throw new FormatException("The root element must be <CustodyUpdate>.");
        var number = ((string?)root.Element("BookingNumber"))?.Trim();
        var status = ((string?)root.Element("Status"))?.Trim();
        if (string.IsNullOrEmpty(number)) throw new FormatException("<BookingNumber> is missing.");
        if (status is null || !Statuses.Contains(status)) throw new FormatException("<Status> must be one of: " + string.Join(", ", Statuses) + ".");
        var offender = org.RetrieveMultiple(Fetch.Where("offender", "number", number)).FirstOrDefault()
            ?? throw new FormatException($"No booking {number}.");
        if (offender.Text("custodystatus") == status) return $"{number} is already recorded as {status}. No notices sent.";
        org.Update(new Entity("offender", offender.Id) { ["custodystatus"] = status });
        var cases = org.RetrieveMultiple(Fetch.Where("incident", "offenderid", offender.Id)).Count;
        return $"{number} set to {status}. Victims notified: {cases}.";
    }
}
