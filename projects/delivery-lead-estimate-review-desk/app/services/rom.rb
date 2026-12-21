# Rough-order-of-magnitude estimate: three-point (PERT) per item, summed, with a stated confidence.
module Rom
  BUDGET_DAYS = 60
  WEEKS_AVAILABLE = 6
  VELOCITY = 11.0
  Z80 = 0.84

  ITEMS = [
    { id: "auth", title: "Sign-in and roles", o: 4, m: 6, p: 12, must: true, note: "Single sign-on is unknown until the client's identity provider is named." },
    { id: "export", title: "Invoice export", o: 3, m: 5, p: 8, must: true, note: "" },
    { id: "pay", title: "Payment retries", o: 5, m: 8, p: 18, must: true, note: "Depends on the processor's sandbox, which is not yet available." },
    { id: "mobile", title: "Mobile app (Flutter)", o: 12, m: 18, p: 30, must: true, note: "Two stores to release through." },
    { id: "admin", title: "Admin console", o: 5, m: 7, p: 11, must: false, note: "" },
    { id: "report", title: "Reporting dashboard", o: 6, m: 9, p: 16, must: false, note: "Data volume not yet known." },
    { id: "migrate", title: "Legacy data migration", o: 4, m: 8, p: 20, must: false, note: "Source schema unseen." }
  ].freeze

  def self.estimate(ids)
    items = ITEMS.select { |i| ids.include?(i[:id]) }
    mean = items.sum { |i| (i[:o] + 4 * i[:m] + i[:p]) / 6.0 }
    sd = Math.sqrt(items.sum { |i| ((i[:p] - i[:o]) / 6.0)**2 })
    p80 = mean + Z80 * sd
    out = { items: items, p50: mean.round(1), p80: p80.round(1), budget: BUDGET_DAYS,
            weeks50: (mean / VELOCITY).round(1), weeks80: (p80 / VELOCITY).round(1), weeks_available: WEEKS_AVAILABLE }
    out[:verdict] = verdict(out)
    out[:cut] = cut_to_fit(ids) if out[:verdict] != "defensible"
    out[:unknowns] = items.reject { |i| i[:note].empty? }.map { |i| "#{i[:title]}: #{i[:note]}" }
    out
  end

  def self.verdict(e)
    fits = ->(d, w) { d <= e[:budget] && w <= e[:weeks_available] }
    return "defensible" if fits.(e[:p80], e[:weeks80])
    return "quote the P80, or cut scope" if fits.(e[:p50], e[:weeks50])

    "over budget even at P50"
  end

  # Drops optional items, largest P80 contribution first, until the P80 fits; never drops a must-have.
  def self.cut_to_fit(ids)
    keep = ids.dup
    dropped = []
    optional = ITEMS.reject { |i| i[:must] }.sort_by { |i| -(i[:p] - i[:o]) }
    optional.each do |i|
      break if estimate_plain(keep)[:ok]

      next unless keep.include?(i[:id])

      keep -= [i[:id]]
      dropped << i[:title]
    end
    { drop: dropped, fits: estimate_plain(keep)[:ok] }
  end

  def self.estimate_plain(ids)
    items = ITEMS.select { |i| ids.include?(i[:id]) }
    mean = items.sum { |i| (i[:o] + 4 * i[:m] + i[:p]) / 6.0 }
    sd = Math.sqrt(items.sum { |i| ((i[:p] - i[:o]) / 6.0)**2 })
    p80 = mean + Z80 * sd
    { ok: p80 <= BUDGET_DAYS && p80 / VELOCITY <= WEEKS_AVAILABLE }
  end
end
