using CutoverDesk.Domain;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.Services.AddControllersWithViews(o => o.Filters.Add(new AutoValidateAntiforgeryTokenAttribute()));
builder.Services.AddSingleton<Desk>();

var app = builder.Build();
app.UseStaticFiles();
app.MapGet("/health", (Desk desk) => Results.Ok(new { status = "ok", vouchers = desk.Migrated().Count }));
app.MapControllerRoute("default", "{controller=Home}/{action=Index}");
app.Run();

public partial class Program;
