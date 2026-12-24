class ApplicationController < ActionController::Base
  around_action :count_queries

  private

  def count_queries
    @queries = 0
    counter = ->(*, payload) { @queries += 1 unless payload[:name].in?([ "SCHEMA", "TRANSACTION" ]) }
    ActiveSupport::Notifications.subscribed(counter, "sql.active_record") { ActiveRecord::Base.uncached { yield } }
  end
end
