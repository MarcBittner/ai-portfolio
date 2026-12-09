using System;
using System.Security.Cryptography;

namespace OrderLedger.Contracts
{
    public static class WebhookSignature
    {
        public static string Sign(string secret, byte[] body)
        {
            using var h = new HMACSHA256(System.Text.Encoding.UTF8.GetBytes(secret));
            return Convert.ToBase64String(h.ComputeHash(body));
        }

        public static bool Verify(string secret, byte[] body, string? headerBase64)
        {
            if (string.IsNullOrEmpty(headerBase64)) return false;
            byte[] given;
            try { given = Convert.FromBase64String(headerBase64); }
            catch (FormatException) { return false; }
            using var h = new HMACSHA256(System.Text.Encoding.UTF8.GetBytes(secret));
            var expected = h.ComputeHash(body);
            if (expected.Length != given.Length) return false;
            var diff = 0;
            for (var i = 0; i < expected.Length; i++) diff |= expected[i] ^ given[i];
            return diff == 0;
        }
    }
}
