class PromotionNoticeJob < ApplicationJob
  queue_as :default

  def perform(entry_id)
    entry = WaitlistEntry.find(entry_id)
    return unless entry.notice_source == "template" && Llm.available?

    text = Llm.rewrite(PromotionNotice.facts(entry), instruction: PromotionNotice::INSTRUCTION, max_tokens: 140)
    return unless PromotionNotice.acceptable?(text, entry)

    updated = false
    entry.with_lock do
      next unless entry.notice_source == "template" && !entry.sent?

      entry.update!(notice_body: text, notice_source: "model")
      updated = true
    end
    return unless updated

    Turbo::StreamsChannel.broadcast_replace_to("cohort_#{entry.cohort_id}", target: "notice-#{entry.id}", partial: "cohorts/notice", locals: { entry: entry })
  end
end
