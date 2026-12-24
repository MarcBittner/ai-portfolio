class Signature
  def self.secret = ENV.fetch("WEBHOOK_SECRET", "demo-webhook-secret")

  def self.sign(body) = OpenSSL::HMAC.hexdigest("SHA256", secret, body)

  def self.valid?(body, given) = ActiveSupport::SecurityUtils.secure_compare(sign(body), given.to_s)
end
