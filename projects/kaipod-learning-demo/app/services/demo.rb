module Demo
  IDLE = 30.minutes
  KEEP = %w[schema_migrations ar_internal_metadata].freeze

  module_function

  def reset!
    conn = ActiveRecord::Base.connection
    ActiveRecord::Base.transaction do
      conn.execute("SELECT pg_advisory_xact_lock(7002)")
      tables = conn.tables - KEEP
      conn.execute("TRUNCATE #{tables.map { |t| conn.quote_table_name(t) }.join(', ')} RESTART IDENTITY CASCADE")
      Rails.application.load_seed
    end
  end

  def reset_if_idle!
    last = AuditEvent.maximum(:created_at)
    reset! if last && last < IDLE.ago && AuditEvent.count > 1
  end
end
