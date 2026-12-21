# Pure Ruby so the Claude Code hook (bin/guard) starts fast. Findings by severity: high blocks, medium is redacted.
module SensitiveGuard
  Finding = Struct.new(:kind, :severity, :text, keyword_init: true)

  PATTERNS = {
    "aws access key" => [:high, /\bAKIA[0-9A-Z]{16}\b/],
    "secret assignment" => [:high, /\b(?:secret|token|password|api[_-]?key)\s*[:=]\s*["']?[A-Za-z0-9+\/_\-]{10,}/i],
    "US SSN" => [:high, /\b\d{3}-\d{2}-\d{4}\b/],
    "email address" => [:medium, /\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b/]
  }.freeze

  CARD = /\b(?:\d[ -]?){13,19}\b/

  def self.luhn?(digits)
    sum = digits.reverse.each_char.each_with_index.sum { |c, i| d = c.to_i; i.odd? ? (d * 2).then { |x| x > 9 ? x - 9 : x } : d }
    (sum % 10).zero?
  end

  def self.scan(text)
    found = PATTERNS.flat_map { |kind, (sev, re)| text.to_enum(:scan, re).map { Finding.new(kind: kind, severity: sev, text: $~[0]) } }
    text.to_enum(:scan, CARD).each do
      raw = $~[0]
      digits = raw.gsub(/\D/, "")
      found << Finding.new(kind: "payment card (Luhn valid)", severity: :high, text: raw) if digits.length.between?(13, 19) && luhn?(digits)
    end
    found
  end

  def self.verdict(text)
    f = scan(text)
    return :block if f.any? { |x| x.severity == :high }

    f.any? ? :redact : :allow
  end

  def self.redact(text)
    scan(text).sort_by { |f| -f.text.length }.inject(text.dup) { |t, f| t.gsub(f.text, "[#{f.kind} removed]") }
  end
end
