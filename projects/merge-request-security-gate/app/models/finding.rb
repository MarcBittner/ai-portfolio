class Finding < ApplicationRecord
  belongs_to :merge_request

  BLOCKING = %w[critical high].freeze

  def on_target? = TargetFinding.exists?(fingerprint: fingerprint)

  def serious_and_new? = BLOCKING.include?(severity) && !on_target?

  def blocking? = serious_and_new? && dismissal_reason.nil?
end
