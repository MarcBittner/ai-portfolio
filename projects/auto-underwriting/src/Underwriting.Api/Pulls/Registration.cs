namespace Underwriting.Api.Pulls;

public static class Registration
{
    /// <summary>Placeholder until the adapters land: registers <see cref="IDataPuller"/> and <see cref="IProviderControls"/>.</summary>
    public static IServiceCollection AddDataPulls(this IServiceCollection services, IConfiguration config) => services;
}
