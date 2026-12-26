using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;

namespace SafeRepro.Pages;

[IgnoreAntiforgeryToken]
public class WrongModel : PageModel
{
    public string Title { get; private set; } = "";
    public string Text { get; private set; } = "";

    public void OnGet() => Say();

    public void OnPost() => Say();

    private void Say() => (Title, Text) = Response.StatusCode switch
    {
        404 => ("There is no page here", "The address may be wrong."),
        413 or 400 => ("This cannot be read", "A message may have 8000 characters."),
        _ => ("The page made a mistake", "Nothing was sent and nothing was stored."),
    };
}
