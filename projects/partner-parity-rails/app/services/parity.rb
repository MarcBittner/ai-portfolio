# Field by field: what each third party holds, translated by its connector, against what we hold.
class Parity
  CONCERNS = { "product" => "Product", "stock" => "Stock", "order" => "Orders", "fulfillment" => "Fulfilment" }.freeze
  Drift = Struct.new(:partner, :kind, :key, :field, :ours, :theirs, keyword_init: true)

  def self.report = new.report

  def report
    checked = Hash.new(0)
    drift = []
    Connectors.all.each do |connector|
      connector.inbound_mappings.merge(connector.outbound_mappings).each do |kind, mapping|
        records = PartnerRecord.where(partner: connector.slug, kind: kind).order(:key)
        ours = our_values(kind, records.map(&:key))
        records.each do |record|
          concern = kind == "availability" ? "stock" : kind
          checked[concern] += 1
          compare(connector, kind, record, mapping, ours[record.key]) { drift << _1 }
        end
      end
    end
    { checked: checked, drift: drift }
  end

  private

  def compare(connector, kind, record, mapping, ours)
    theirs = mapping.normalize(record.data)
    if ours.nil?
      yield Drift.new(partner: connector.slug, kind: kind, key: record.key, field: "record", ours: "missing", theirs: "present")
      return
    end
    theirs.each do |name, value|
      next if ours[name] == value

      yield Drift.new(partner: connector.slug, kind: kind, key: record.key, field: name, ours: ours[name], theirs: value)
    end
  end

  def our_values(kind, keys)
    case kind
    when "product" then Product.where(sku: keys).to_h { [_1.sku, _1.attributes.slice("title", "price_cents", "currency")] }
    when "stock" then StockItem.where(sku: keys).to_h { [_1.sku, { "on_hand" => _1.on_hand }] }
    when "availability" then StockItem.where(sku: keys).to_h { [_1.sku, { "available" => _1.available }] }
    when "order" then Order.where(number: keys).to_h { [_1.number, { "sku" => _1.sku, "quantity" => _1.quantity }] }
    when "fulfillment" then Order.where(number: keys).to_h { [_1.number, { "state" => _1.state }] }
    end
  end
end
