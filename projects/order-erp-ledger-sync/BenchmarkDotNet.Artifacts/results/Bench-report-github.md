```

BenchmarkDotNet v0.14.0, Ubuntu 24.04.5 LTS (Noble Numbat)
AMD Ryzen 9 5950X, 1 CPU, 28 logical and 14 physical cores
.NET SDK 8.0.428
  [Host]   : .NET 8.0.34 (8.0.3426.52217), X64 RyuJIT AVX2
  ShortRun : .NET 8.0.34 (8.0.3426.52217), X64 RyuJIT AVX2

Job=ShortRun  IterationCount=3  LaunchCount=1  
WarmupCount=3  

```
| Method                        | Mean            | Error           | StdDev         | Gen0    | Gen1    | Allocated |
|------------------------------ |----------------:|----------------:|---------------:|--------:|--------:|----------:|
| Tax                           |       0.4007 ns |       0.3105 ns |      0.0170 ns |       - |       - |         - |
| VerifyWebhookSignature        |   1,896.9415 ns |   2,889.3196 ns |    158.3734 ns |  0.0286 |       - |     480 B |
| BuildF0911Batch_1000_journals | 501,958.0785 ns | 396,236.1040 ns | 21,719.0380 ns | 39.0625 | 38.0859 |  670209 B |
| PlaceOrderAndPost_InMemory    |  19,933.0227 ns |  27,357.5964 ns |  1,499.5622 ns |  2.9297 |  0.1221 |   49440 B |
