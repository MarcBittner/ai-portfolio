using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;

namespace FeeChange.Desk;

/// <summary>Which shared types a program's compiled code refers to, read from the assembly itself.</summary>
public static class CodeRefs
{
    private static readonly Dictionary<Assembly, HashSet<string>> Seen = [];

    public static HashSet<string> Of(Assembly program)
    {
        lock (Seen)
        {
            if (Seen.TryGetValue(program, out var known)) return known;
            using var file = new PEReader(File.OpenRead(program.Location));
            var meta = file.GetMetadataReader();
            var names = new HashSet<string>();
            foreach (var handle in meta.TypeReferences)
                names.Add(meta.GetString(meta.GetTypeReference(handle).Name));
            return Seen[program] = names;
        }
    }
}
