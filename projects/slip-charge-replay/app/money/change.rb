# A proposed change: its code, plus what its author says it is allowed to touch.
class Change
  COLUMNS = %i[dock discount tax boater_total platform_fee marina_payout].freeze

  Entry = Struct.new(:key, :title, :story, :calculator, :may_change, :columns, :scope, keyword_init: true) do
    def source
      File.read(Rails.root.join("app/money/changes/#{key}.rb"))
    end

    def allows?(reservation)
      may_change.call(reservation)
    end
  end

  ALL = [
    Entry.new(key: "one_rounding_helper", title: "Use one rounding helper for all money",
              story: "An assistant was asked to tidy the charge code. The diff is short and reads well.",
              calculator: "Changes::OneRoundingHelper", may_change: ->(_) { false }, columns: [],
              scope: "Nothing. A clean-up must not move a cent."),
    Entry.new(key: "euro_vat_included", title: "Treat European prices as VAT included",
              story: "The first marina in France lists prices with VAT already inside.",
              calculator: "Changes::EuroVatIncluded", may_change: ->(r) { r.marina.currency == "EUR" },
              columns: %i[dock tax boater_total platform_fee marina_payout], scope: "Euro bookings only."),
    Entry.new(key: "euro_vat_by_currency", title: "VAT included, second attempt",
              story: "The same feature, after the replay showed who else it reached.",
              calculator: "Changes::EuroVatByCurrency", may_change: ->(r) { r.marina.currency == "EUR" },
              columns: %i[dock tax boater_total platform_fee marina_payout], scope: "Euro bookings only."),
    Entry.new(key: "long_stay_discount", title: "10% off stays of 28 nights or more",
              story: "Marina operators asked for a monthly rate.",
              calculator: "Changes::LongStayDiscount", may_change: ->(r) { r.nights >= 28 },
              columns: %i[discount tax boater_total platform_fee marina_payout], scope: "Stays of 28 nights or more."),
    Entry.new(key: "long_stay_discount_balanced", title: "Monthly discount, second attempt",
              story: "The same discount, carried through tax, fee and marina payout.",
              calculator: "Changes::LongStayDiscountBalanced", may_change: ->(r) { r.nights >= 28 },
              columns: %i[discount tax boater_total platform_fee marina_payout], scope: "Stays of 28 nights or more.")
  ].freeze

  def self.find(key)
    ALL.find { |c| c.key == key }
  end
end
