require "csv"
require "json"

# Fictional supplier statements. Each has a control total printed on the supplier's own statement.
class FeedSample
  Sample = Struct.new(:key, :label, :supplier, :format, :delimiter, :raw, :control_total, :expected, :blurb, keyword_init: true)

  HOTEL = <<~CSV
    Conf No,Guest,Check-in,Room Rev,Comm,Cur
    HX-1001,Alvarez/Marta,03/14/2027,1240.00,124.00,USD
    HX-1002,Okafor/Daniel,03/20/2027,860.50,86.05,USD
    HX-1003,Lindqvist/Anna,04/02/2027,2310.00,231.00,USD
    HX-1003,Lindqvist/Anna,04/02/2027,2310.00,231.00,USD
    ,Patel/Rohan,04/09/2027,540.00,54.00,USD
    HX-1006,Moreau/Claire,04/11/2027,700.00,910.00,USD
    HX-1007,Tanaka/Ken,13/45/2027,420.00,42.00,USD
    HX-1008,Brooks/Dana,05/01/2027,1980.00,198.00,USD
  CSV

  CRUISE = JSON.pretty_generate([
    { booking: { id: "CR-5501", lead_passenger: "Nguyen, Linh" }, sailing: { departs: "2027-06-02" }, fare: { gross_minor: 489_000, commission_minor: 48_900, currency: "USD" } },
    { booking: { id: "CR-5502", lead_passenger: "Hughes, Tom" }, sailing: { departs: "2027-06-09" }, fare: { gross_minor: 312_500, commission_minor: 31_250, currency: "USD" } },
    { booking: { id: "CR-5503", lead_passenger: "Rossi, Elena" }, sailing: { departs: "2027-07-14" }, fare: { gross_minor: 725_000, commission_minor: 72_500, currency: "USD" } },
    { booking: { id: "CR-5504", lead_passenger: "Kim, Soo" }, sailing: { departs: "2027-07-21" }, fare: { gross_minor: 280_000, commission_minor: -28_000, currency: "USD" } },
    { booking: { id: "CR-5505", lead_passenger: "Ibrahim, Layla" }, sailing: { departs: "2027-08-03" }, fare: { gross_minor: 640_000, commission_minor: 64_000, currency: "USD" } },
    { booking: { id: "CR-5506", lead_passenger: "Fischer, Paul" }, sailing: { departs: "2027-08-17" }, fare: { gross_minor: 198_000, commission_minor: 19_800, currency: "USD" } }
  ])

  TOUR = <<~CSV
    Referenz;Reisender;Abreise;Preis;Provision;Waehrung
    TO-77/1;Becker, Jonas;14.03.2027;1.299,00;129,90;EUR
    TO-77/2;Schmidt, Eva;21.03.2027;2.450,00;245,00;EUR
    TO-77/3;Weber, Lukas;02.04.2027;880,00;88,00;EUR
    TO-77/4;Wagner, Mia;11.04.2027;1.520,50;152,05;EUR
    TO-77/5;Hoffmann, Ben;19.04.2027;3.100,00;310,00;EUR
  CSV

  ALL = [
    Sample.new(key: "hotel", label: "Hotel consortium (CSV, US dates)", supplier: "hotel-consortium", format: :csv, delimiter: ",",
               raw: HOTEL, control_total: "1876.05",
               expected: { "ref" => "Conf No", "traveler" => "Guest", "start_on" => "Check-in", "gross" => "Room Rev", "commission" => "Comm", "currency" => "Cur" },
               blurb: "Eight lines with a duplicate, a missing reference, a commission larger than the sale and an impossible date."),
    Sample.new(key: "cruise", label: "Cruise line (JSON, nested, amounts in cents)", supplier: "cruise-line", format: :json, delimiter: nil,
               raw: CRUISE, control_total: "2084.50",
               expected: { "ref" => "booking.id", "traveler" => "booking.lead_passenger", "start_on" => "sailing.departs", "gross" => "fare.gross_minor", "commission" => "fare.commission_minor", "currency" => "fare.currency" },
               blurb: "Nested JSON, integer cents, and one negative commission (a clawback)."),
    Sample.new(key: "tour", label: "Tour operator (CSV, semicolons, decimal commas)", supplier: "tour-operator", format: :csv, delimiter: ";",
               raw: TOUR, control_total: "939.95",
               expected: { "ref" => "Referenz", "traveler" => "Reisender", "start_on" => "Abreise", "gross" => "Preis", "commission" => "Provision", "currency" => "Waehrung" },
               blurb: "German headers, 1.299,00 style amounts, and a statement total that is 15.00 off.")
  ].freeze

  def self.find(key) = ALL.find { |s| s.key == key } || raise(ActiveRecord::RecordNotFound, "unknown sample #{key}")

  def self.rows(sample)
    case sample.format
    when :csv
      CSV.parse(sample.raw, headers: true, col_sep: sample.delimiter).map(&:to_h)
    when :json
      JSON.parse(sample.raw).map { |h| flatten(h) }
    end
  end

  def self.columns(sample) = rows(sample).flat_map(&:keys).uniq

  def self.flatten(hash, prefix = nil)
    hash.each_with_object({}) do |(k, v), out|
      key = prefix ? "#{prefix}.#{k}" : k.to_s
      v.is_a?(Hash) ? out.merge!(flatten(v, key)) : out[key] = v
    end
  end
end
