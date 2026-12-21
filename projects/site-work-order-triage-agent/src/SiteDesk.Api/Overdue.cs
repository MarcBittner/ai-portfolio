namespace SiteDesk;

public static class Overdue
{
    // Shipped behaviour: compares calendar dates only, so an order due at 06:00 is not
    // reported overdue until the next day. Kept so the patch can be shown side by side.
    public static bool Legacy(WorkOrder o, DateTime siteNow) =>
        o.Status != Status.Done && siteNow.Date > o.DueLocal.Date;

    public static bool Fixed(WorkOrder o, DateTime siteNow) =>
        o.Status != Status.Done && siteNow > o.DueLocal;

    public const string Patch =
@"--- a/Overdue.cs
+++ b/Overdue.cs
-    o.Status != Status.Done && siteNow.Date > o.DueLocal.Date;
+    o.Status != Status.Done && siteNow > o.DueLocal;";
}
