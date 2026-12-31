using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;

namespace ParamCheck.Revit;

[Transaction(TransactionMode.Manual)]
public class ApplyChangeList : IExternalCommand
{
    public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
    {
        var picker = new FileOpenDialog("Change list (*.csv)|*.csv");
        if (picker.Show() != ItemSelectionDialogResult.Confirmed) return Result.Cancelled;
        var path = ModelPathUtils.ConvertModelPathToUserVisiblePath(picker.GetSelectedModelPath());

        List<Change> changes;
        try { changes = Changes.Read(File.ReadAllText(path)); }
        catch (Exception e) when (e is FormatException or IOException) { message = e.Message; return Result.Failed; }

        var doc = commandData.Application.ActiveUIDocument.Document;
        var report = new List<string>();
        var applied = 0;
        // One transaction, so a single Undo takes the whole list back.
        using var transaction = new Transaction(doc, "Apply change list");
        transaction.Start();
        foreach (var change in changes)
        {
            var result = Apply(doc, change);
            if (result == "applied") applied++;
            else report.Add($"{change.ElementId} {change.Parameter}: {result}");
        }
        transaction.Commit();

        TaskDialog.Show("Apply change list", $"Applied {applied} of {changes.Count}.\n{string.Join("\n", report.Take(30))}");
        return Result.Succeeded;
    }

    private static string Apply(Document doc, Change change)
    {
        if (doc.GetElement(new ElementId(change.ElementId)) is not { } element) return "element not found";
        if (change.Parameter == "TypeName")
        {
            if (doc.GetElement(element.GetTypeId()) is not ElementType type) return "no type";
            return Set(type.Name, change, value => type.Name = value);
        }
        var parameter = change.Parameter == "Mark"
            ? element.get_Parameter(BuiltInParameter.ALL_MODEL_MARK)
            : element.LookupParameter("Fire Rating");
        // A type parameter would change every instance of the type, which the list never asked for.
        if (parameter is null) return "not an instance parameter here; set it on the type by hand";
        if (parameter.IsReadOnly) return "read-only";
        return Set(parameter.AsString() ?? "", change, value => parameter.Set(value));
    }

    private static string Set(string current, Change change, Action<string> write)
    {
        switch (Changes.Decide(current, change))
        {
            case Decision.AlreadyDone: return "already set";
            case Decision.Stale: return $"skipped, the model now says \"{current}\"";
        }
        try { write(change.New); return "applied"; }
        catch (Autodesk.Revit.Exceptions.ArgumentException e) { return e.Message; }
    }
}
