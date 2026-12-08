# The model proposes; this decides what is kept. A model answer is untrusted input.
module MappingValidator
  Result = Struct.new(:mapping, :sources, :rejected, keyword_init: true)

  def self.call(proposal, columns, fallback)
    mapping = {}
    sources = {}
    rejected = []
    proposal = {} unless proposal.is_a?(Hash)

    Canonical::FIELDS.each do |field|
      col = proposal[field]
      if col.nil? || col == ""
        next
      elsif !col.is_a?(String) || !columns.include?(col)
        rejected << "#{field}: model named '#{col}', which is not a column in this feed"
      elsif mapping.value?(col)
        rejected << "#{field}: model reused column '#{col}'"
      else
        mapping[field] = col
        sources[field] = "model"
      end
    end

    Canonical::FIELDS.each do |field|
      next if mapping.key?(field)

      col = fallback[field]
      if col && !mapping.value?(col)
        mapping[field] = col
        sources[field] = "rules"
      else
        sources[field] = "unmapped"
      end
    end
    Result.new(mapping: mapping, sources: sources, rejected: rejected)
  end
end
