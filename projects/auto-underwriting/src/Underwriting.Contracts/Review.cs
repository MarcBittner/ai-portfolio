using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

namespace Underwriting.Contracts
{
    public enum ReviewStatus { Open, InfoRequested, AwaitingSecondReview, Approved, Declined }
    public enum ReviewActionKind { Approve, Decline, RequestInfo }

    public sealed record ReviewCase(
        long Id,
        long ApplicationId,
        ExceptionKind Kind,
        ReviewStatus Status,
        bool RequiresSecondReviewer,
        IReadOnlyList<string> Reasons,
        DateTimeOffset CreatedAt,
        DateTimeOffset SlaDueAt,
        string? ClaimedBy,
        DateTimeOffset? LeaseExpiresAt,
        string? FirstReviewer,
        string? ResolvedBy,
        DateTimeOffset? ResolvedAt,
        IReadOnlyList<string> ReasonCodes,
        string? LastActionKey,
        int Version)
    {
        public bool IsResolved => Status is ReviewStatus.Approved or ReviewStatus.Declined;
        public bool IsClaimed(DateTimeOffset now) => ClaimedBy != null && LeaseExpiresAt > now;
    }

    public sealed record ReviewAction(ReviewActionKind Kind, string Reviewer, string Reason, IReadOnlyList<string> ReasonCodes, string IdempotencyKey);

    public sealed class ReviewRuleException : Exception
    {
        public ReviewRuleException(string code, string message) : base(message) => Code = code;
        public string Code { get; }
    }

    /// <summary>State changes of a review case. Pure; the store applies the result only if the version has not moved.</summary>
    public static class ReviewWorkflow
    {
        public const int MinReasonLength = 10;
        public const int MaxReasonLength = 500;

        public const string AlreadyResolved = "already_resolved";
        public const string Claimed = "claimed";
        public const string NotClaimed = "not_claimed";
        public const string FourEyes = "four_eyes";
        public const string InvalidReason = "invalid_reason";
        public const string InvalidReasonCodes = "invalid_reason_codes";
        public const string KeyReuse = "idempotency_key_reuse";

        public static TimeSpan Sla(ExceptionKind kind) => kind switch
        {
            ExceptionKind.PullFailure => TimeSpan.FromHours(4),
            ExceptionKind.DataConflict => TimeSpan.FromHours(8),
            _ => TimeSpan.FromHours(24),
        };

        public static ReviewCase Claim(ReviewCase c, string reviewer, DateTimeOffset now, TimeSpan lease)
        {
            if (c.IsResolved) throw new ReviewRuleException(AlreadyResolved, "This case is already resolved");
            if (c.FirstReviewer == reviewer) throw new ReviewRuleException(FourEyes, "A second reviewer must take this case");
            if (c.IsClaimed(now) && c.ClaimedBy != reviewer) throw new ReviewRuleException(Claimed, "Another reviewer holds this case");
            return c with { ClaimedBy = reviewer, LeaseExpiresAt = now + lease, Version = c.Version + 1 };
        }

        /// <summary>The trimmed reason a reviewer must give for any action, including asking for an override.</summary>
        public static string RequireReason(string reason)
        {
            var text = reason.Trim();
            if (text.Length < MinReasonLength || text.Length > MaxReasonLength)
                throw new ReviewRuleException(InvalidReason, $"Give a reason of {MinReasonLength} to {MaxReasonLength} characters");
            return text;
        }

        /// <summary>Returns <paramref name="c"/> itself when this exact action has already been applied.</summary>
        public static ReviewCase Act(ReviewCase c, ReviewAction action, DateTimeOffset now)
        {
            // Kept in the order given: a notice lists the principal reasons by weight.
            var codes = action.ReasonCodes.Distinct().ToList();
            var request = Hash(action.Reviewer + "\n" + action.IdempotencyKey);
            var key = request + "." + Hash(action.Kind + "\n" + action.Reason.Trim() + "\n" + string.Join(",", codes.OrderBy(x => x, StringComparer.Ordinal)));
            if (c.LastActionKey == key) return c;
            if (c.LastActionKey?.StartsWith(request + ".", StringComparison.Ordinal) == true)
                throw new ReviewRuleException(KeyReuse, "That Idempotency-Key was already used for a different action");

            if (c.IsResolved) throw new ReviewRuleException(AlreadyResolved, "This case is already resolved");
            if (c.FirstReviewer == action.Reviewer) throw new ReviewRuleException(FourEyes, "A second reviewer must act on this case");
            if (c.ClaimedBy != action.Reviewer || !c.IsClaimed(now)) throw new ReviewRuleException(NotClaimed, "Claim the case before acting on it");

            RequireReason(action.Reason);
            if (action.Kind == ReviewActionKind.Decline)
            {
                // Regulation B, 12 CFR 1002.9(b)(2): a decline states its specific principal reasons.
                if (codes.Count == 0 || codes.Count > ReasonCodes.MaxPerNotice || codes.Any(x => !ReasonCodes.All.ContainsKey(x)))
                    throw new ReviewRuleException(InvalidReasonCodes, $"A decline needs 1 to {ReasonCodes.MaxPerNotice} known reason codes");
            }
            else if (codes.Count > 0)
            {
                throw new ReviewRuleException(InvalidReasonCodes, "Reason codes apply to declines only");
            }

            var released = c with { ClaimedBy = null, LeaseExpiresAt = null, LastActionKey = key, Version = c.Version + 1 };
            switch (action.Kind)
            {
                case ReviewActionKind.RequestInfo:
                    return released with { Status = ReviewStatus.InfoRequested };
                case ReviewActionKind.Decline:
                    return released with { Status = ReviewStatus.Declined, ResolvedBy = action.Reviewer, ResolvedAt = now, ReasonCodes = codes };
                case ReviewActionKind.Approve:
                    return c.RequiresSecondReviewer && c.FirstReviewer == null
                        ? released with { Status = ReviewStatus.AwaitingSecondReview, FirstReviewer = action.Reviewer }
                        : released with { Status = ReviewStatus.Approved, ResolvedBy = action.Reviewer, ResolvedAt = now };
                default:
                    throw new InvalidOperationException("Unknown action " + action.Kind);
            }
        }

        static string Hash(string text)
        {
            using var sha = SHA256.Create();
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(text)), 0, 16).Replace("-", "");
        }
    }
}
