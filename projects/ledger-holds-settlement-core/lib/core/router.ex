defmodule Core.Router do
  use Plug.Router
  alias Core.{Book, Ledger, Webhook}

  @index File.read!(Path.join(__DIR__, "../../priv/index.html"))
  @external_resource Path.join(__DIR__, "../../priv/index.html")

  plug(Plug.Parsers,
    parsers: [:json],
    json_decoder: Jason,
    pass: ["*/*"],
    body_reader: {Core.RawBody, :read, []}
  )

  plug(:match)
  plug(:dispatch)

  get "/" do
    conn |> put_resp_content_type("text/html") |> send_resp(200, @index)
  end

  get("/health", do: json(conn, 200, %{status: "ok"}))

  get "/api/state" do
    json(conn, 200, view(Ledger.book()))
  end

  post "/api/reset" do
    Ledger.reset()
    json(conn, 200, %{status: "reset"})
  end

  post "/api/deposits" do
    p = conn.body_params
    run(conn, &Book.deposit(&1, p["key"], p["account"], p["amount"]))
  end

  post "/api/transfers" do
    p = conn.body_params

    run(
      conn,
      &Book.transfer(&1, p["key"], p["from"], p["to"], p["amount"], p["requester"] || "anonymous")
    )
  end

  post "/api/approvals/:id/:decision" when decision in ["approve", "reject"] do
    p = conn.body_params

    run(
      conn,
      &Book.decide(&1, id, p["approver"] || "anonymous", String.to_existing_atom(decision))
    )
  end

  post "/api/holds" do
    p = conn.body_params
    run(conn, &Book.hold(&1, p["key"], p["account"], p["amount"]))
  end

  post "/api/holds/:id/capture" do
    run(conn, &Book.capture(&1, id, conn.body_params["amount"]))
  end

  post "/api/holds/:id/release" do
    run(conn, &Book.release(&1, id))
  end

  post "/api/interest" do
    run(conn, &Book.accrue_interest(&1, to_string(conn.body_params["day"] || "day-1")))
  end

  post "/api/exceptions/:id/:action" when action in ["retry", "release"] do
    run(conn, &Book.resolve_exception(&1, id, String.to_existing_atom(action)))
  end

  post "/api/outbox/deliver" do
    run(conn, fn b -> {:ok, Book.deliver_round(b), %{status: "round complete"}} end)
  end

  get "/api/statements/:account" do
    acct = URI.decode(account)

    if Map.has_key?(Ledger.book().accounts, acct),
      do: json(conn, 200, Book.statement(Ledger.book(), acct)),
      else: json(conn, 404, %{error: "unknown_account"})
  end

  get "/api/check" do
    seed = String.to_integer(conn.params["seed"] || "1")
    json(conn, 200, Core.Check.run(seed, 400))
  end

  post "/webhooks/processor" do
    body = conn.assigns[:raw_body] || ""

    case Webhook.valid?(body, List.first(get_req_header(conn, "x-signature"))) do
      true -> run(conn, &Book.apply_event(&1, conn.body_params))
      false -> json(conn, 401, %{error: "bad_signature"})
    end
  end

  post "/api/demo/processor-event" do
    p = conn.body_params

    body =
      Jason.encode!(%{
        id: p["id"],
        type: p["type"],
        hold_id: p["hold_id"],
        amount: p["amount"],
        reason: p["reason"]
      })

    sig = if p["tamper"], do: Webhook.sign(body <> "x"), else: Webhook.sign(body)

    if Webhook.valid?(body, sig) do
      run(conn, &Book.apply_event(&1, Jason.decode!(body)))
    else
      json(conn, 401, %{error: "bad_signature", signature: sig})
    end
  end

  match(_, do: json(conn, 404, %{error: "not_found"}))

  defp run(conn, fun) do
    case Ledger.call(fun) do
      {:ok, result} -> json(conn, 200, result)
      {:error, reason} -> json(conn, status_for(reason), %{error: Atom.to_string(reason)})
    end
  end

  defp status_for(r) when r in [:four_eyes], do: 403

  defp status_for(r)
       when r in [:unknown_hold, :unknown_approval, :unknown_exception, :unknown_account],
       do: 404

  defp status_for(r) when r in [:hold_closed, :already_decided, :already_resolved], do: 409
  defp status_for(_), do: 422

  defp json(conn, status, data) do
    conn |> put_resp_content_type("application/json") |> send_resp(status, Jason.encode!(data))
  end

  defp view(b) do
    %{
      policy: %{
        approval_over: Book.approval_over(),
        daily_limit: Book.daily_limit(),
        rate_bps: Book.rate_bps()
      },
      accounts:
        for {id, a} <- Enum.sort(b.accounts) do
          %{
            id: id,
            name: a.name,
            kind: a.kind,
            balance: b.balances[id],
            held: Book.held(b, id),
            available: Book.available(b, id),
            spent_today: Map.get(b.spent, id, 0)
          }
        end,
      entries: b.entries |> Enum.take(40),
      holds: for({_, h} <- Enum.sort(b.holds), do: h),
      approvals: for({_, a} <- Enum.sort(b.approvals), do: a),
      exceptions: for({_, x} <- Enum.sort(b.exceptions), do: x),
      outbox:
        for(
          e <- Enum.take(Enum.reverse(b.outbox), 12),
          do:
            Map.put(
              e,
              :signature,
              Webhook.sign(Jason.encode!(%{id: e.id, type: e.type, data: e.data}))
            )
        ),
      invariants: for({n, ok} <- Book.invariants(b), do: %{name: n, ok: ok})
    }
  end
end
