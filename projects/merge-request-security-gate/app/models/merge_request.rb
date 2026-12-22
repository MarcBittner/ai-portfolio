class MergeRequest < ApplicationRecord
  has_many :jobs, -> { order(:id) }, dependent: :delete_all
  has_many :findings, -> { order(:id) }, dependent: :delete_all
  has_many :approvals, dependent: :delete_all

  def current_approvals = approvals.select { |a| a.head_sha == head_sha }

  def events = Event.where(iid: iid).order(id: :desc)

  def record!(actor, message) = Event.create!(iid: iid, actor: actor, message: message)
end
