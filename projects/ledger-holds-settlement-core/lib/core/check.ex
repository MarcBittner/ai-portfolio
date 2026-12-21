defmodule Core.Check do
  @moduledoc "Random operation sequences replayed against a fresh book, with every invariant checked after every step."
  alias Core.Book

  @accounts ["cust:acme", "cust:globex"]

  def run(seed, steps) do
    :rand.seed(:exsss, {seed, 7, 13})
    ops = for i <- 1..steps, do: random_op(i)
    {book, failures} = Enum.reduce(ops, {Book.new(), []}, &step/2)

    %{
      seed: seed,
      steps: steps,
      entries: length(book.entries),
      failures: Enum.reverse(failures),
      invariants: names(book)
    }
  end

  def step(op, {book, failures}) do
    book = apply_op(book, op)
    bad = for {name, false} <- Book.invariants(book), do: %{op: inspect(op), invariant: name}
    {book, bad ++ failures}
  end

  defp names(book), do: Enum.map(Book.invariants(book), &elem(&1, 0))

  def apply_op(book, op) do
    case run_op(book, op) do
      {:ok, b, _} -> b
      {:error, _} -> book
    end
  end

  defp run_op(b, {:deposit, k, a, n}), do: Book.deposit(b, k, a, n)
  defp run_op(b, {:transfer, k, f, t, n, who}), do: Book.transfer(b, k, f, t, n, who)
  defp run_op(b, {:hold, k, a, n}), do: Book.hold(b, k, a, n)
  defp run_op(b, {:accrue, day}), do: Book.accrue_interest(b, "d#{day}")

  defp run_op(b, {:approve, i, who}),
    do: pick(Book.pending_approvals(b), i, &Book.decide(b, &1, who, :approve))

  defp run_op(b, {:reject, i, who}),
    do: pick(Book.pending_approvals(b), i, &Book.decide(b, &1, who, :reject))

  defp run_op(b, {:capture, i, n}), do: pick(Book.open_holds(b), i, &Book.capture(b, &1, n))
  defp run_op(b, {:release, i}), do: pick(Book.open_holds(b), i, &Book.release(b, &1))

  defp run_op(b, {:event, id, type, i, n}) do
    holds = Map.keys(b.holds) |> Enum.sort()
    hold = if holds == [], do: nil, else: Enum.at(holds, rem(i, length(holds)))
    Book.apply_event(b, %{"id" => id, "type" => type, "hold_id" => hold, "amount" => n})
  end

  defp run_op(b, {:retry, i}),
    do: pick(Book.open_exceptions(b), i, &Book.resolve_exception(b, &1, :retry))

  defp pick([], _, _), do: {:error, :nothing_to_pick}
  defp pick(ids, i, fun), do: fun.(Enum.at(ids, rem(i, length(ids))))

  defp random_op(i) do
    acct = Enum.random(@accounts)
    amt = Enum.random([1, 50, 999, 5_000, 12_000, 25_000, 60_000])
    key = "k#{:rand.uniform(max(div(i, 2), 1))}"

    case :rand.uniform(12) do
      1 ->
        {:deposit, key, acct, amt * 3}

      2 ->
        {:deposit, key, acct, amt}

      3 ->
        {:transfer, key, acct, other(acct), amt, Enum.random(["ana", "bo"])}

      4 ->
        {:transfer, key, acct, other(acct), amt, "ana"}

      5 ->
        {:hold, key, acct, amt}

      6 ->
        {:capture, :rand.uniform(50), Enum.random([nil, amt])}

      7 ->
        {:release, :rand.uniform(50)}

      8 ->
        {:approve, :rand.uniform(50), Enum.random(["ana", "bo"])}

      9 ->
        {:reject, :rand.uniform(50), "bo"}

      10 ->
        {:accrue, :rand.uniform(30)}

      11 ->
        {:event, "ev#{:rand.uniform(max(div(i, 3), 1))}",
         Enum.random(["settlement.completed", "settlement.failed"]), :rand.uniform(50),
         Enum.random([nil, amt])}

      12 ->
        {:retry, :rand.uniform(50)}
    end
  end

  defp other("cust:acme"), do: "cust:globex"
  defp other(_), do: "cust:acme"
end
