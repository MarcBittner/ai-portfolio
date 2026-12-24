class SearchController < ApplicationController
  EXAMPLES = [ "written notice of delay", "liquidated damages", "second mill" ].freeze

  def show
    @query = params[:q].to_s.strip.first(100)
    @result = ProductionPage.search(@query) if @query.present?
  end
end
