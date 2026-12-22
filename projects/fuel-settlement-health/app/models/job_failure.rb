class JobFailure < ApplicationRecord
  CAUSES = {
    "CardNetworkTimeout" => "The card network answers late and Sidekiq retries. Safe only if the job can run twice.",
    "ActiveRecord::LockWaitTimeout" => "Payout job holds a carrier row lock while calling the bank. Commit first, then call.",
    "ActiveRecord::RecordNotFound" => "Job enqueued inside a transaction, so it ran before the row was committed. Enqueue after commit."
  }.freeze

  def self.record!(job_class, error, at: Time.current)
    message = error.message.gsub(/\d+/, "N")
    create!(job_class: job_class, error_class: error.class.name, message: message, created_at: at)
  end

  def self.groups
    group(:job_class, :error_class, :message)
      .order(Arel.sql("count(*) DESC"), :error_class)
      .pluck(:job_class, :error_class, :message, Arel.sql("count(*)"), Arel.sql("max(created_at)"))
      .map do |job, error, message, count, last|
        { job: job, error: error, message: message, count: count, last: last.utc.strftime("%b %-d %H:%M UTC"), cause: CAUSES[error] }
      end
  end
end
