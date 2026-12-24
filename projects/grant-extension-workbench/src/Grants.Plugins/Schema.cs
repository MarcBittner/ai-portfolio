namespace Grants.Plugins;

public static class Tables
{
    public const string Opportunity = "grt_fundingopportunity";
    public const string Application = "grt_application";
    public const string Award = "grt_award";
    public const string Disbursement = "grt_disbursement";
}

public static class Status
{
    public const int Draft = 1;
    public const int UnderReview = 2;
    public const int Awarded = 3;
}

public static class Roles
{
    public const string Caseworker = "Caseworker";
    public const string Manager = "Grants Manager";
}

public static class Messages
{
    public const string ApproveAward = "grt_ApproveAward";
}
