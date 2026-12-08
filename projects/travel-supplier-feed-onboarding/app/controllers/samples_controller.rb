class SamplesController < ApplicationController
  def show
    @sample = FeedSample.find(params[:key])
  end
end
