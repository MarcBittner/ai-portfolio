namespace VictimPortal.Web.Data;

public sealed record Text2(string En, string Es)
{
    public string In(string language) => language == "es" ? Es : En;
}

public sealed record Option(string Value, Text2 Label);

public sealed record Field(string Name, string Type, Text2 Label, Text2? Help, IReadOnlyList<Option> Options);

public sealed record ContentType(string Entity, Text2 Title, IReadOnlyList<Field> Fields)
{
    public Field Field(string name) => Fields.First(f => f.Name == name);
}

public static class ContentTypes
{
    public static readonly ContentType Claim = new("claim",
        new("File a compensation claim", "Presentar una solicitud de compensación"),
        [
            new("expensetype", "choice", new("Expense type", "Tipo de gasto"), null,
            [
                new("counselling", new("Counselling", "Terapia")),
                new("medical", new("Medical care", "Atención médica")),
                new("lostwages", new("Lost wages", "Salario perdido")),
                new("property", new("Locks and property", "Cerraduras y propiedad")),
            ]),
            new("amount", "money", new("Amount in dollars", "Monto en dólares"), new("Up to 25,000.", "Hasta 25,000."), []),
            new("expensedate", "date", new("Date of expense", "Fecha del gasto"), new("On or after the date of the incident.", "En la fecha del incidente o después."), []),
        ]);
}

public static class Words
{
    private static readonly Dictionary<string, Text2> All = new()
    {
        ["title"] = new("Victim Services Portal", "Portal de Servicios a Víctimas"),
        ["skip"] = new("Skip to main content", "Saltar al contenido principal"),
        ["mycase"] = new("My case", "Mi caso"),
        ["desk"] = new("Advocate desk", "Mesa del defensor"),
        ["signedin"] = new("Signed in as", "Sesión iniciada como"),
        ["switch"] = new("Switch person", "Cambiar persona"),
        ["language"] = new("Language", "Idioma"),
        ["reset"] = new("Reset sample data", "Restablecer datos de ejemplo"),
        ["case"] = new("Case", "Caso"),
        ["offense"] = new("Offense", "Delito"),
        ["status"] = new("Status", "Estado"),
        ["advocate"] = new("Your advocate", "Su defensor"),
        ["hearing"] = new("Next hearing", "Próxima audiencia"),
        ["custody"] = new("Custody status of the accused", "Estado de custodia del acusado"),
        ["updates"] = new("Updates for you", "Avisos para usted"),
        ["noupdates"] = new("No updates yet.", "Todavía no hay avisos."),
        ["claims"] = new("Your claims", "Sus solicitudes"),
        ["noclaims"] = new("You have not filed a claim.", "No ha presentado ninguna solicitud."),
        ["claim"] = new("Claim", "Solicitud"),
        ["expense"] = new("Expense", "Gasto"),
        ["amount"] = new("Amount", "Monto"),
        ["submit"] = new("Submit claim", "Enviar solicitud"),
        ["choose"] = new("Choose one", "Elija una opción"),
        ["sent"] = new("Claim received.", "Solicitud recibida."),
        ["In custody"] = new("In custody", "Detenido"),
        ["Released"] = new("Released", "Liberado"),
        ["Transferred"] = new("Transferred", "Trasladado"),
        ["Received"] = new("Received", "Recibida"),
        ["In review"] = new("In review", "En revisión"),
        ["Approved"] = new("Approved", "Aprobada"),
        ["Denied"] = new("Denied", "Denegada"),
        ["Open"] = new("Open", "Abierto"),
        ["In prosecution"] = new("In prosecution", "En proceso judicial"),
        ["err-amount"] = new("Enter an amount between 1 and 25,000.", "Escriba un monto entre 1 y 25,000."),
        ["err-date"] = new("Enter a date between the incident and today.", "Escriba una fecha entre el incidente y hoy."),
        ["err-expense-type"] = new("Choose an expense type.", "Elija un tipo de gasto."),
        ["err-not-your-case"] = new("That case is not linked to your account.", "Ese caso no está vinculado a su cuenta."),
        ["n-claim-received"] = new("We received claim {0}.", "Recibimos la solicitud {0}."),
        ["n-claim-In review"] = new("Claim {0} is now in review.", "La solicitud {0} está en revisión."),
        ["n-claim-Approved"] = new("Claim {0} was approved.", "La solicitud {0} fue aprobada."),
        ["n-claim-Denied"] = new("Claim {0} was denied. Your advocate can explain how to appeal.", "La solicitud {0} fue denegada. Su defensor puede explicarle cómo apelar."),
        ["n-custody-Released"] = new("{0} has been released from custody. Call your advocate to review your safety plan.", "{0} ha sido liberado. Llame a su defensor para revisar su plan de seguridad."),
        ["n-custody-Transferred"] = new("{0} has been moved to another facility.", "{0} ha sido trasladado a otro centro."),
        ["n-custody-In custody"] = new("{0} is in custody.", "{0} está detenido."),
    };

    public static string Get(string key, string language) => All.TryGetValue(key, out var t) ? t.In(language) : key;
}
