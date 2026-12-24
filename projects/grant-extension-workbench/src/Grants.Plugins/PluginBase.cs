using Microsoft.Xrm.Sdk;

namespace Grants.Plugins;

public sealed record PluginScope(
    IPluginExecutionContext Context,
    IOrganizationService User,
    IOrganizationService System,
    ITracingService Trace);

public abstract class PluginBase : IPlugin
{
    public void Execute(IServiceProvider serviceProvider)
    {
        var context = (IPluginExecutionContext)serviceProvider.GetService(typeof(IPluginExecutionContext))!;
        var factory = (IOrganizationServiceFactory)serviceProvider.GetService(typeof(IOrganizationServiceFactory))!;
        var trace = (ITracingService)serviceProvider.GetService(typeof(ITracingService))!;
        var scope = new PluginScope(context, factory.CreateOrganizationService(context.UserId),
            factory.CreateOrganizationService(null), trace);
        try
        {
            trace.Trace("{0}: message={1} stage={2} depth={3} correlation={4}",
                GetType().Name, context.MessageName, context.Stage, context.Depth, context.CorrelationId);
            Run(scope);
        }
        catch (InvalidPluginExecutionException e)
        {
            trace.Trace("{0}: refused: {1}", GetType().Name, e.Message);
            throw;
        }
        catch (Exception e)
        {
            // Callers get a reference number, never the exception text.
            trace.Trace("{0}: unexpected {1}", GetType().Name, e.GetType().Name);
            throw new InvalidPluginExecutionException(
                $"The request could not be completed. Quote reference {context.CorrelationId} to support.");
        }
    }

    protected abstract void Run(PluginScope scope);
}
