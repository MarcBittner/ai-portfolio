module Connectors
  # A third party is declared, not hand coded:
  #
  #   inbound :stock, by: %i[push pull] do   # how their data reaches us
  #     key "item_code"                      # their id field
  #     field :on_hand, from: "qty", as: :integer
  #   end
  #
  # `outbound` is the other direction: what we send them.
  class Base
    Field = Struct.new(:name, :from, :as)

    class Mapping
      attr_reader :kind, :by, :fields, :key_field

      def initialize(kind, by: [], &block)
        @kind = kind.to_s
        @by = Array(by)
        @fields = []
        instance_eval(&block)
      end

      def key(source) = @key_field = source

      def field(name, from:, as: :string) = @fields << Field.new(name.to_s, from, as)

      def normalize(payload)
        fields.to_h { |f| [f.name, coerce(payload.fetch(f.from), f.as)] }
      end

      def denormalize(ours)
        fields.to_h { |f| [f.from, ours.fetch(f.name)] }
      end

      private

      def coerce(value, as)
        case as
        when Hash then as.fetch(value)
        when :integer then Integer(value.to_s, 10)
        when :cents then (BigDecimal(value.to_s) * 100).to_i
        when :upcase then value.to_s.upcase
        else value.to_s
        end
      end
    end

    class << self
      def registry = @registry ||= {}

      def title(value = nil) = value ? @title = value : @title

      def slug = name.demodulize.underscore

      def inbound_mappings = @inbound_mappings ||= {}

      def outbound_mappings = @outbound_mappings ||= {}

      def inbound(kind, by:, &block)
        inbound_mappings[kind.to_s] = Mapping.new(kind, by: by, &block)
      end

      def outbound(kind, &block)
        outbound_mappings[kind.to_s] = Mapping.new(kind, &block)
      end

      def inherited(child)
        super
        Base.registry[child.name.demodulize.underscore] = child
      end
    end
  end

  def self.all = [Catalog, Warehouse, Marketplace]

  def self.find(slug) = all.find { _1.slug == slug.to_s }
end
