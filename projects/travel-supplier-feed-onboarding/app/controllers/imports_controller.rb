class ImportsController < ApplicationController
  def new
    @samples = FeedSample::ALL
  end

  def propose
    sample = FeedSample.find(params[:sample])
    outcome = MappingProposer.call(sample, visitor: visitor)
    import = Import.create!(
      sample_key: sample.key, supplier: sample.supplier, mapping_json: outcome.mapping.to_json,
      mapping_sources_json: outcome.sources.to_json, model_tier: outcome.tier, model_label: outcome.label, model_note: outcome.note
    )
    redirect_to import, status: :see_other
  end

  def show
    @import = Import.find(params[:id])
    @sample = FeedSample.find(@import.sample_key)
    @columns = FeedSample.columns(@sample)
  end

  def create
    import = Import.find(params[:import_id])
    chosen = Canonical::FIELDS.to_h { |f| [f, params.dig(:mapping, f).presence] }.compact
    columns = FeedSample.columns(FeedSample.find(import.sample_key))
    if chosen.values.uniq.size != chosen.size || !(chosen.values - columns).empty?
      return redirect_to import, alert: "Each column can be used once, and only columns from the feed.", status: :see_other
    end

    sources = import.mapping_sources.merge(chosen.select { |f, c| import.mapping[f] != c }.transform_values { "you" })
    import.update!(mapping_json: chosen.to_json, mapping_sources_json: sources.to_json)
    Importer.call(import)
    import.finance_note, import.finance_note_source = FinanceNote.call(import, visitor: visitor)
    import.save!
    redirect_to import, status: :see_other
  end
end
