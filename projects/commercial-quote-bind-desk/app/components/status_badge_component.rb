class StatusBadgeComponent < ViewComponent::Base
  LABELS = {
    "verified" => [ "Checked", "good" ], "needs_review" => [ "Needs an agent", "warn" ], "rejected" => [ "Rejected", "bad" ],
    "quoted" => [ "Quoted", "good" ], "declined" => [ "Declined", "bad" ], "bound" => [ "Bound", "good" ]
  }.freeze

  def initialize(status)
    @label, @tone = LABELS.fetch(status.to_s, [ status.to_s.humanize, "warn" ])
  end

  def call = content_tag(:span, @label, class: "badge #{@tone}")
end
