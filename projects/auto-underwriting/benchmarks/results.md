```

BenchmarkDotNet v0.14.0, Ubuntu 24.04.5 LTS (Noble Numbat)
AMD Ryzen 9 5950X, 1 CPU, 28 logical and 14 physical cores
.NET SDK 8.0.428
  [Host]   : .NET 8.0.34 (8.0.3426.52217), X64 RyuJIT AVX2
  ShortRun : .NET 8.0.34 (8.0.3426.52217), X64 RyuJIT AVX2

Job=ShortRun  IterationCount=3  LaunchCount=1  
WarmupCount=3  

```
| Method           | Mean     | Error     | StdDev    | Gen0   | Allocated |
|----------------- |---------:|----------:|----------:|-------:|----------:|
| Evaluate_Approve | 5.417 us |  2.599 us | 0.1425 us | 0.1755 |   2.91 KB |
| Evaluate_Decline | 5.814 us |  1.751 us | 0.0960 us | 0.2136 |   3.49 KB |
| Fingerprint      | 3.297 us | 11.582 us | 0.6349 us | 0.2098 |   3.48 KB |
