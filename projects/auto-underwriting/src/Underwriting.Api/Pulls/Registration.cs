using Microsoft.Extensions.DependencyInjection.Extensions;

namespace Underwriting.Api.Pulls;

public static class Registration
{
    /// <summary>Registers <see cref="IDataPuller"/> and <see cref="IProviderControls"/>, backed by the fake providers.</summary>
    public static IServiceCollection AddDataPulls(this IServiceCollection services, IConfiguration config)
    {
        services.AddOptions<PullOptions>()
            .Bind(config.GetSection(PullOptions.Section))
            .Validate(o => o.IsValid(), "A value in the Pulls configuration section is out of range")
            .ValidateOnStart();
        services.TryAddSingleton(TimeProvider.System);
        services.AddSingleton<CircuitBreakers>();
        services.AddSingleton<ProviderControls>();
        services.AddSingleton<IProviderControls>(p => p.GetRequiredService<ProviderControls>());
        services.AddSingleton<ICreditBureau, FakeCreditBureau>();
        services.AddSingleton<IIncomeVerifier, FakeIncomeVerifier>();
        services.AddSingleton<IIdentityCheck, FakeIdentityCheck>();
        services.AddSingleton<IDataPuller, DataPuller>();
        return services;
    }
}
