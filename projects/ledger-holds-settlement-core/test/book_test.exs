defmodule Core.BookTest do
  use ExUnit.Case, async: true
  alias Core.Book

  defp funded do
    {:ok, b, _} = Book.deposit(Book.new(), "d1", "cust:acme", 100_000)
    {:ok, b, _} = Book.deposit(b, "d2", "cust:globex", 50_000)
    b
  end

  defp invariants_hold?(b), do: Enum.all?(Book.invariants(b), &elem(&1, 1))

  test "a repeated idempotency key returns the first result and posts nothing" do
    b = funded()
    {:ok, again, res} = Book.deposit(b, "d1", "cust:acme", 100_000)
    assert res.replayed
    assert again.balances == b.balances
    assert length(again.entries) == length(b.entries)
  end

  test "a hold removes funds from available but not from the balance" do
    {:ok, b, %{hold: h}} = Book.hold(funded(), "h1", "cust:acme", 30_000)
    assert Book.available(b, "cust:acme") == 70_000
    assert b.balances["cust:acme"] == 100_000

    assert {:error, :insufficient_funds} =
             Book.transfer(b, "t1", "cust:acme", "cust:globex", 70_001, "ana")

    assert h == "H1"
  end

  test "a partial capture settles part and keeps the rest held; the rest can be released" do
    {:ok, b, %{hold: h}} = Book.hold(funded(), "h1", "cust:acme", 15_000)
    {:ok, b, %{status: "partially_settled"}} = Book.capture(b, h, 10_000)
    assert b.balances["cust:acme"] == 90_000
    assert Book.held(b, "cust:acme") == 5_000
    assert {:error, :exceeds_hold} = Book.capture(b, h, 5_001)
    {:ok, b, _} = Book.release(b, h)
    assert Book.available(b, "cust:acme") == 90_000
    assert {:error, :hold_closed} = Book.capture(b, h, 1)
    assert invariants_hold?(b)
  end

  test "a transfer over the approval threshold waits for a second person" do
    {:ok, b, %{approval: a, status: "pending_approval"}} =
      Book.transfer(funded(), "t1", "cust:acme", "cust:globex", 25_000, "ana")

    assert Book.available(b, "cust:acme") == 75_000
    assert {:error, :four_eyes} = Book.decide(b, a, "ana", :approve)
    {:ok, b, %{status: "posted"}} = Book.decide(b, a, "bo", :approve)
    assert b.balances["cust:globex"] == 75_000
    assert Book.held(b, "cust:acme") == 0
    assert {:error, :already_decided} = Book.decide(b, a, "cy", :approve)
  end

  test "a rejected approval frees the hold and moves nothing" do
    {:ok, b, %{approval: a}} =
      Book.transfer(funded(), "t1", "cust:acme", "cust:globex", 25_000, "ana")

    {:ok, b, _} = Book.decide(b, a, "bo", :reject)
    assert Book.available(b, "cust:acme") == 100_000
    assert b.balances["cust:globex"] == 50_000
  end

  test "the daily limit stops a customer sending more than it allows" do
    {:ok, b, _} = Book.deposit(Book.new(), "d", "cust:acme", 900_000)
    {:ok, b, _} = Book.transfer(b, "t1", "cust:acme", "cust:globex", 20_000, "ana")
    {:ok, b, _} = Book.transfer(b, "t2", "cust:acme", "cust:globex", 20_000, "ana")

    assert {:error, :limit_exceeded} =
             Book.transfer(b, "t3", "cust:acme", "cust:globex", 20_000 + 20_000 + 10_000, "ana")
  end

  test "a duplicate processor event is applied once" do
    {:ok, b, %{hold: h}} = Book.hold(funded(), "h1", "cust:acme", 12_000)
    ev = %{"id" => "e1", "type" => "settlement.completed", "hold_id" => h}
    {:ok, b, %{status: "settled"}} = Book.apply_event(b, ev)
    {:ok, b2, %{status: "duplicate"}} = Book.apply_event(b, ev)
    assert b2.balances == b.balances
  end

  test "a failed settlement opens an exception that a retry resolves" do
    {:ok, b, %{hold: h}} = Book.hold(funded(), "h1", "cust:acme", 12_000)

    {:ok, b, %{status: "exception"}} =
      Book.apply_event(b, %{"id" => "e1", "type" => "settlement.failed", "hold_id" => h})

    [x] = Book.open_exceptions(b)
    {:ok, b, _} = Book.resolve_exception(b, x, :retry)
    assert b.balances["cust:acme"] == 88_000
    assert Book.open_exceptions(b) == []
  end

  test "a completed event for a closed hold becomes an exception, not a crash" do
    {:ok, b, %{hold: h}} = Book.hold(funded(), "h1", "cust:acme", 12_000)
    {:ok, b, _} = Book.release(b, h)

    {:ok, b, %{status: "exception"}} =
      Book.apply_event(b, %{"id" => "e1", "type" => "settlement.completed", "hold_id" => h})

    assert Book.open_exceptions(b) != []
  end

  test "interest carries its remainder, so a small balance still earns its cent" do
    {:ok, b, _} = Book.deposit(Book.new(), "d", "cust:acme", 1_000)
    day = fn b, d -> elem(Book.accrue_interest(b, "d#{d}"), 1) end
    b8 = Enum.reduce(1..8, b, &day.(&2, &1))
    assert b8.balances["cust:acme"] == 1_000
    assert day.(b8, 9).balances["cust:acme"] == 1_001
  end

  test "interest for the same day is posted once" do
    {:ok, b, _} = Book.deposit(Book.new(), "d", "cust:acme", 100_000_000)
    {:ok, b1, _} = Book.accrue_interest(b, "d1")
    {:ok, b2, _} = Book.accrue_interest(b1, "d1")
    assert b1.balances == b2.balances
  end

  test "a statement closes on the live balance" do
    s = Book.statement(funded(), "cust:acme")
    assert s.opening == 0 and s.closing == s.balance
    s2 = Book.statement(funded(), "cust:acme", 2)
    assert s2.opening == 0
    assert s2.closing == s2.balance
  end
end
