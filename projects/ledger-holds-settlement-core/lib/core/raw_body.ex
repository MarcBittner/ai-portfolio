defmodule Core.RawBody do
  @moduledoc "Keeps the exact request bytes: a webhook signature covers the body as sent, not as re-encoded."

  def read(conn, opts) do
    with {:ok, body, conn} <- Plug.Conn.read_body(conn, opts) do
      {:ok, body, Plug.Conn.assign(conn, :raw_body, body)}
    end
  end
end
