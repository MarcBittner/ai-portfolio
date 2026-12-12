class AuditController < ApplicationController
  def index
    @events = AuditEvent.order(id: :desc).limit(80)
    @intact = AuditEvent.intact?
  end
end
