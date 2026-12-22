using System.Globalization;

namespace VictimPortal.Web.Data;

public sealed class Entity
{
    public Entity(string logicalName, Guid id = default)
    {
        LogicalName = logicalName;
        Id = id;
    }

    public string LogicalName { get; }
    public Guid Id { get; set; }
    public Dictionary<string, object?> Attributes { get; } = new();

    public object? this[string name]
    {
        get => Attributes.GetValueOrDefault(name);
        set => Attributes[name] = value;
    }

    public string Text(string name) => this[name] switch
    {
        null => "",
        DateOnly d => d.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
        DateTime t => t.ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture),
        IFormattable f => f.ToString(null, CultureInfo.InvariantCulture),
        var v => v.ToString() ?? "",
    };

    public Guid Ref(string name) => this[name] is Guid g ? g : Guid.Empty;

    public Entity Clone()
    {
        var copy = new Entity(LogicalName, Id);
        foreach (var (k, v) in Attributes) copy[k] = v;
        return copy;
    }
}

public enum Stage { PreValidation = 10, PreOperation = 20, PostOperation = 40 }

public sealed record PluginContext(string Message, Stage Stage, Entity Target, Entity? PreImage, IOrgService Service);

public interface IPlugin
{
    string Entity { get; }
    string Message { get; }
    Stage Stage { get; }
    void Execute(PluginContext context);
}

public sealed class InvalidPluginExecutionException(string code) : Exception(code);

public interface IOrgService
{
    Guid Create(Entity entity);
    void Update(Entity entity);
    Entity Retrieve(string logicalName, Guid id);
    IReadOnlyList<Entity> RetrieveMultiple(string fetchXml);
}

public sealed record TraceLine(string Step, string Result);

public sealed class OrgService(IEnumerable<IPlugin> plugins) : IOrgService
{
    public const int TableCap = 200;
    private readonly Dictionary<string, List<Entity>> _tables = new();
    private readonly List<IPlugin> _plugins = plugins.OrderBy(p => p.Stage).ToList();
    private readonly object _gate = new();

    public List<TraceLine> Trace { get; } = new();

    public void Atomically(Action action)
    {
        lock (_gate) action();
    }

    public void Clear()
    {
        lock (_gate)
        {
            _tables.Clear();
            Trace.Clear();
        }
    }

    public IReadOnlyList<TraceLine> RecentTrace()
    {
        lock (_gate) return Trace.TakeLast(12).Reverse().ToList();
    }

    public Guid Create(Entity entity)
    {
        lock (_gate)
        {
            var target = entity.Clone();
            if (target.Id == Guid.Empty) target.Id = Guid.NewGuid();
            Run("Create", target, null, Stage.PreValidation);
            Run("Create", target, null, Stage.PreOperation);
            var table = Table(target.LogicalName);
            table.Add(target);
            if (table.Count > TableCap) table.RemoveAt(0);
            Run("Create", target, null, Stage.PostOperation);
            return target.Id;
        }
    }

    public void Update(Entity entity)
    {
        lock (_gate)
        {
            var row = Find(entity.LogicalName, entity.Id);
            var before = row.Clone();
            var target = entity.Clone();
            Run("Update", target, before, Stage.PreValidation);
            Run("Update", target, before, Stage.PreOperation);
            foreach (var (k, v) in target.Attributes) row[k] = v;
            Run("Update", target, before, Stage.PostOperation);
        }
    }

    public Entity Retrieve(string logicalName, Guid id)
    {
        lock (_gate) return Find(logicalName, id).Clone();
    }

    public IReadOnlyList<Entity> RetrieveMultiple(string fetchXml)
    {
        var query = FetchXml.Parse(fetchXml);
        lock (_gate) return query.Apply(Table(query.Entity)).Select(e => e.Clone()).ToList();
    }

    private void Run(string message, Entity target, Entity? before, Stage stage)
    {
        foreach (var plugin in _plugins)
        {
            if (plugin.Stage != stage || plugin.Message != message || plugin.Entity != target.LogicalName) continue;
            var step = $"{plugin.GetType().Name} · {message} of {target.LogicalName} · {stage}";
            try
            {
                plugin.Execute(new PluginContext(message, stage, target, before, this));
                Log(step, "ran");
            }
            catch (InvalidPluginExecutionException e)
            {
                Log(step, "rejected: " + e.Message);
                throw;
            }
        }
    }

    private void Log(string step, string result)
    {
        Trace.Add(new TraceLine(step, result));
        if (Trace.Count > TableCap) Trace.RemoveAt(0);
    }

    private List<Entity> Table(string name) =>
        _tables.TryGetValue(name, out var t) ? t : _tables[name] = new List<Entity>();

    private Entity Find(string name, Guid id) =>
        Table(name).FirstOrDefault(e => e.Id == id) ?? throw new KeyNotFoundException($"{name} {id} not found");
}
