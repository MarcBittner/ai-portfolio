defmodule Core.Webhook do
  @moduledoc "HMAC-SHA256 signing for inbound and outbound webhooks."

  def secret, do: System.get_env("WEBHOOK_SECRET") || "demo-shared-secret"

  def sign(body) when is_binary(body) do
    :crypto.mac(:hmac, :sha256, secret(), body) |> Base.encode16(case: :lower)
  end

  def valid?(body, signature) when is_binary(signature) do
    Plug.Crypto.secure_compare(sign(body), String.downcase(signature))
  end

  def valid?(_, _), do: false
end
