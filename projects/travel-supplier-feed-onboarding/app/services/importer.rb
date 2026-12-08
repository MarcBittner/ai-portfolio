class Importer
  Row = Struct.new(:ref, :traveler, :start_on, :gross, :commission, :currency, keyword_init: true)

  def self.call(import)
    new(import).call
  end

  def initialize(import)
    @import = import
    @sample = FeedSample.find(import.sample_key)
    @mapping = import.mapping
  end

  def call
    rows = FeedSample.rows(@sample)
    seen = {}
    accepted = []
    rejects = []

    rows.each_with_index do |raw, i|
      row, reason = build(raw)
      reason ||= "duplicate reference #{row.ref} in this statement" if row && seen[row.ref]
      if reason
        rejects << { row_number: i + 1, reason: reason, raw: raw.to_json, commission: reject_commission(raw) }
      else
        seen[row.ref] = true
        accepted << row
      end
    end

    persist(rows.size, accepted, rejects)
  rescue StandardError => e
    OpsEvent.record("import_error", "#{e.class}: #{e.message}".first(200), import_id: @import.id)
    raise
  end

  private

  def value(raw, field)
    col = @mapping[field]
    col && raw[col]
  end

  def build(raw)
    missing = Canonical::REQUIRED.reject { |f| @mapping[f] }
    return [nil, "feed has no column mapped for #{missing.join(', ')}"] if missing.any?

    ref = value(raw, "ref").to_s.strip
    return [nil, "missing booking reference"] if ref.empty?

    start_on = Normalizer.date(value(raw, "start_on"))
    gross = Normalizer.cents(value(raw, "gross"), @mapping["gross"])
    commission = Normalizer.cents(value(raw, "commission"), @mapping["commission"])
    currency = value(raw, "currency").to_s.strip.upcase
    row = Row.new(ref: ref, traveler: value(raw, "traveler").to_s.strip, start_on: start_on, gross: gross, commission: commission, currency: currency)

    return [row, "currency '#{currency}' is not a 3-letter code"] unless currency.match?(/\A[A-Z]{3}\z/)
    return [row, "negative gross sale"] if gross.negative?
    return [row, "negative commission (clawback): needs finance review"] if commission.negative?
    return [row, "commission #{Normalizer.format_cents(commission)} exceeds the sale #{Normalizer.format_cents(gross)}"] if commission > gross

    [row, nil]
  rescue Normalizer::Invalid => e
    [nil, e.message]
  end

  def reject_commission(raw)
    Normalizer.cents(value(raw, "commission"), @mapping["commission"])
  rescue Normalizer::Invalid
    0
  end

  def persist(total, accepted, rejects)
    skipped = 0
    Import.transaction do
      accepted.each do |row|
        booking = Booking.find_or_initialize_by(supplier: @import.supplier, ref: row.ref)
        if booking.persisted?
          skipped += 1
          next
        end
        booking.update!(import: @import, traveler: row.traveler, start_on: row.start_on, gross_cents: row.gross,
                        commission_cents: row.commission, currency: row.currency)
      end
      @import.import_rejects.destroy_all
      rejects.each { |r| @import.import_rejects.create!(r.slice(:row_number, :reason, :raw)) }

      @import.update!(
        state: "imported", rows_total: total, rows_ok: accepted.size - skipped, rows_skipped: skipped, rows_rejected: rejects.size,
        control_total_cents: Normalizer.cents(@sample.control_total, "total"),
        accepted_total_cents: accepted.sum(&:commission),
        rejected_total_cents: rejects.sum { |r| r[:commission] },
        currency: accepted.first&.currency
      )
    end
    OpsEvent.record("import", "#{@sample.supplier}: #{accepted.size - skipped} new, #{skipped} already imported, #{rejects.size} rejected",
                    import_id: @import.id, reasons: rejects.map { |r| r[:reason].gsub(/[\d.,]+/, "#").first(60) }.tally)
    @import
  end
end
