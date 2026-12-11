module Policy
  RULES = {
    "GUARANTEE" => { section: "2.1", title: "No promised results", waivable: false,
                     text: "Material must not promise or guarantee an investment result." },
    "SUPERLATIVE" => { section: "2.2", title: "No unsupported superlatives", waivable: true,
                       text: "Words such as best, leading or number one need a named, dated source." },
    "NET" => { section: "3.1", title: "Net beside gross", waivable: false,
               text: "Gross performance must be shown together with net performance." },
    "PERIODS" => { section: "3.2", title: "Standard time periods", waivable: true,
                   text: "Fund returns must show 1, 5 and 10 year figures, or since inception." },
    "PASTPERF" => { section: "3.3", title: "Past-performance disclaimer", waivable: false,
                    text: "A return figure needs a statement that past performance does not guarantee future results." },
    "HYPOTHETICAL" => { section: "3.4", title: "No hypothetical returns to retail", waivable: false,
                        text: "Hypothetical or back-tested performance must not appear in retail material." },
    "TESTIMONIAL" => { section: "4.1", title: "Paid testimonials disclosed", waivable: true,
                       text: "A client quote must say whether the client was paid." },
    "SAFETY" => { section: "4.2", title: "Safety claims name the risk", waivable: true,
                  text: "Calling an investment safe or low-risk requires saying that money can be lost." }
  }.freeze

  GUARANTEE = /(?<!not )\bguaranteed?\b(?! future)|\brisk[- ]free\b|\bwill (?:deliver|return|outperform|grow)\b/i
  SUPER = /\b(?:best|leading|unmatched|number one|top-performing)\b/i
  BENIGN = /\bbest (?:interests?|efforts)\b|\bleading indicators\b/i
  RETURN = /\b(?:return(?:ed|s)?|gained|yield(?:ed|s)?|irr)\b[^.]*?\d+(?:\.\d+)?%|\d+(?:\.\d+)?% (?:gross |net )?(?:annual )?(?:return|yield|irr)/i
  GROSS = /\bgross\b/i
  NET = /\bnet\b/i
  HYPO = /\bhypothetical(?:ly)?\b|\bback-?tested\b|\bwould have (?:earned|returned|grown)\b/i
  QUOTE = /["“][^"”]+["”][^.]*\b(?:says|said)\b/i
  SAFE = /\b(?:safe|low[- ]risk|secure place)\b/i

  module_function

  def claims(text)
    text.split(/(?<=[.!?])\s+|\n+/).map(&:strip).reject(&:empty?)
  end

  def check_claim(claim, document)
    doc = document.downcase
    out = []
    flag = ->(rule, m) { out << { "rule" => rule, "words" => m[0] }.merge(RULES[rule].transform_keys(&:to_s)) }

    return out if claim.downcase.start_with?("past performance")

    (m = GUARANTEE.match(claim)) && flag.("GUARANTEE", m)
    (m = SUPER.match(claim.gsub(BENIGN, ""))) && flag.("SUPERLATIVE", m)
    (m = HYPO.match(claim)) && flag.("HYPOTHETICAL", m)
    (m = QUOTE.match(claim)) && doc !~ /\b(?:paid|compensat\w+)\b/ && flag.("TESTIMONIAL", m)
    (m = SAFE.match(claim)) && doc !~ /\blose (?:money|value)\b|\bloss of principal\b/ && flag.("SAFETY", m)
    if (m = RETURN.match(claim))
      flag.("NET", m) if GROSS.match?(claim) && !NET.match?(claim)
      periods = doc.include?("since inception") || [1, 5, 10].all? { |n| doc.include?("#{n}-year") }
      flag.("PERIODS", m) unless periods
      flag.("PASTPERF", m) unless doc.include?("past performance")
    end
    out
  end

  def check_document(text)
    claims(text).each_with_index.map { |c, i| { "n" => i, "text" => c, "findings" => check_claim(c, text) } }
  end
end
