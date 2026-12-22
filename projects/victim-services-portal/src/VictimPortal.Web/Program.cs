using Microsoft.AspNetCore.Mvc;
using VictimPortal.Web.Data;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllersWithViews(o => o.Filters.Add(new AutoValidateAntiforgeryTokenAttribute()));
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<IPlugin, ClaimValidationPlugin>();
builder.Services.AddSingleton<IPlugin, ClaimNumberPlugin>();
builder.Services.AddSingleton<IPlugin, ClaimTaskPlugin>();
builder.Services.AddSingleton<IPlugin, ClaimWorkflowPlugin>();
builder.Services.AddSingleton<IPlugin, ClaimStatusNoticePlugin>();
builder.Services.AddSingleton<IPlugin, CustodyNoticePlugin>();
builder.Services.AddSingleton<OrgService>();
builder.Services.AddSingleton<Portal>();

var app = builder.Build();
app.UseStaticFiles();
app.MapGet("/health", (Portal portal) => Results.Ok(new { status = "ok", people = portal.People().Count }));
app.MapControllerRoute("default", "{controller=Portal}/{action=Index}/{id?}");
app.Run();

public partial class Program;
