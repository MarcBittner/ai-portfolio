class AuditController < ApplicationController
  def index
    @events = OpsEvent.order(id: :desc).limit(40)
  end

  def reset
    Seed.reset!
    OpsEvent.record("reset", "demo data restored to the starting state")
    redirect_to audit_path
  end
end
