defmodule Core.Application do
  use Application

  @impl true
  def start(_type, _args) do
    port = String.to_integer(System.get_env("PORT") || "8080")

    children =
      [Core.Ledger] ++
        if Application.get_env(:core, :serve, true) do
          [{Bandit, plug: Core.Router, port: port}]
        else
          []
        end

    Supervisor.start_link(children, strategy: :one_for_one, name: Core.Supervisor)
  end
end
