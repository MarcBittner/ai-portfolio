# Adds new impressions to the per-campaign totals. Marking and adding are one statement,
# so a retry or a second worker cannot count a row twice.
class RollupJob < ActiveJob::Base
  queue_as :default

  SQL = <<~SQL.freeze
    WITH batch AS (
      UPDATE impressions SET rolled_up = TRUE WHERE NOT rolled_up
      RETURNING campaign_id, price_micros
    )
    INSERT INTO spend_totals (campaign_id, impressions, spend_micros)
    SELECT campaign_id, COUNT(*), SUM(price_micros) FROM batch GROUP BY campaign_id
    ON CONFLICT (campaign_id) DO UPDATE
    SET impressions = spend_totals.impressions + EXCLUDED.impressions,
        spend_micros = spend_totals.spend_micros + EXCLUDED.spend_micros
  SQL

  def perform
    ApplicationRecord.connection.execute(SQL)
  end
end
