class DonationRequest
  include ActiveModel::Model
  include ActiveModel::Attributes

  FREQUENCIES = %w[once monthly yearly].freeze
  CARDS = {
    "approves" => "Test card that approves",
    "declines" => "Test card that declines",
    "drops" => "Test card that charges, then the connection drops"
  }.freeze
  MIN_CENTS = 100
  MAX_CENTS = 2_500_000

  attribute :name, :string
  attribute :email, :string
  attribute :amount_cents, :integer
  attribute :expected_total_cents, :integer
  attribute :frequency, :string, default: "once"
  attribute :cover_fee, :boolean, default: false
  attribute :card, :string, default: "approves"

  validates :name, presence: { message: "Enter your name." }, length: { maximum: 80, message: "Use 80 characters or fewer." }
  validates :email, format: { with: URI::MailTo::EMAIL_REGEXP, message: "Enter an email address so we can send a receipt." },
                    length: { maximum: 120, message: "Use 120 characters or fewer." }
  validates :amount_cents, numericality: { greater_than_or_equal_to: MIN_CENTS, less_than_or_equal_to: MAX_CENTS,
                                           message: "Give between $1 and $25,000." }
  validates :frequency, inclusion: { in: FREQUENCIES }
  validates :card, inclusion: { in: CARDS.keys }

  def email = super.to_s.strip.downcase

  def recurring? = frequency != "once"
  def total_cents = Fee.total_cents(amount_cents, cover: cover_fee)

  # The card choice is left out: retrying the same gift on another card is still the same gift.
  def digest(campaign)
    Digest::SHA256.hexdigest([campaign.id, email, amount_cents, frequency, cover_fee].join("|"))
  end
end
