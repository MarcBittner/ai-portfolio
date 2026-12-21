defmodule Core.RouterTest do
  use ExUnit.Case, async: false
  import Plug.Test
  import Plug.Conn

  setup do
    Core.Ledger.reset()
    :ok
  end

  defp req(method, path, body \\ nil, headers \\ []) do
    raw = if is_binary(body), do: body, else: if(body, do: Jason.encode!(body), else: "")
    conn = conn(method, path, raw) |> put_req_header("content-type", "application/json")
    conn = Enum.reduce(headers, conn, fn {k, v}, c -> put_req_header(c, k, v) end)
    c = Core.Router.call(conn, Core.Router.init([]))
    {c.status, Jason.decode!(c.resp_body)}
  end

  test "health and the state view" do
    assert {200, %{"status" => "ok"}} = req(:get, "/health")
    assert {200, %{"accounts" => accounts, "invariants" => inv}} = req(:get, "/api/state")
    assert length(accounts) == 4 and Enum.all?(inv, & &1["ok"])
  end

  test "a deposit and its replay" do
    body = %{key: "d1", account: "cust:acme", amount: 1000}
    assert {200, %{"tx" => _}} = req(:post, "/api/deposits", body)
    assert {200, %{"replayed" => true}} = req(:post, "/api/deposits", body)
  end

  test "overdraw is a 422 and four eyes is a 403" do
    req(:post, "/api/deposits", %{key: "d1", account: "cust:acme", amount: 100_000})

    assert {422, %{"error" => "insufficient_funds"}} =
             req(:post, "/api/transfers", %{
               key: "t1",
               from: "cust:globex",
               to: "cust:acme",
               amount: 10,
               requester: "ana"
             })

    {200, %{"approval" => a}} =
      req(:post, "/api/transfers", %{
        key: "t2",
        from: "cust:acme",
        to: "cust:globex",
        amount: 30_000,
        requester: "ana"
      })

    assert {403, %{"error" => "four_eyes"}} =
             req(:post, "/api/approvals/#{a}/approve", %{approver: "ana"})

    assert {200, %{"status" => "posted"}} =
             req(:post, "/api/approvals/#{a}/approve", %{approver: "bo"})
  end

  test "the processor webhook rejects a wrong signature and accepts a right one" do
    req(:post, "/api/deposits", %{key: "d1", account: "cust:acme", amount: 100_000})

    {200, %{"hold" => h}} =
      req(:post, "/api/holds", %{key: "h1", account: "cust:acme", amount: 5_000})

    body = Jason.encode!(%{id: "e1", type: "settlement.completed", hold_id: h})
    assert {401, _} = req(:post, "/webhooks/processor", body, [{"x-signature", "deadbeef"}])
    assert {401, _} = req(:post, "/webhooks/processor", body)

    assert {200, %{"status" => "settled"}} =
             req(:post, "/webhooks/processor", body, [{"x-signature", Core.Webhook.sign(body)}])

    assert {200, %{"status" => "duplicate"}} =
             req(:post, "/webhooks/processor", body, [{"x-signature", Core.Webhook.sign(body)}])
  end

  test "the in-app random check reports no failures" do
    assert {200, %{"failures" => [], "steps" => 400}} = req(:get, "/api/check?seed=3")
  end
end
