class GalleryController < ApplicationController
  def show
    base = Insight.new(class_code: "bakery", evidence: %w[bakery ovens], guidance_id: "HM-4.1",
                       guidance_quote: Catalog.passage("HM-4.1")["text"], source: "language model", status: "verified")
    @insights = [
      base,
      base.with(status: "needs_review", evidence: [ "bakery" ], problems: [ "Fewer than two words in the description point to this class, so an agent should confirm." ]),
      base.with(status: "rejected", class_code: "fireworks", guidance_id: nil, guidance_quote: nil, problems: [ "No class code we write matches this answer." ])
    ]
  end
end
