defmodule Core.PropertyTest do
  use ExUnit.Case, async: true
  use ExUnitProperties
  alias Core.{Book, Check}

  defp acct, do: member_of(["cust:acme", "cust:globex"])
  defp amt, do: member_of([1, 50, 999, 5_000, 12_000, 25_000, 60_000, 300_000])
  defp who, do: member_of(["ana", "bo"])
  defp key, do: map(integer(1..12), &"k#{&1}")
  defp idx, do: integer(1..40)

  defp op do
    nilable = one_of([constant(nil), amt()])

    one_of([
      map(tuple({key(), acct(), amt()}), fn {k, a, n} -> {:deposit, k, a, n} end),
      map(tuple({key(), acct(), amt(), who()}), fn {k, a, n, w} ->
        {:transfer, k, a, other(a), n, w}
      end),
      map(tuple({key(), acct(), amt()}), fn {k, a, n} -> {:hold, k, a, n} end),
      map(tuple({idx(), nilable}), fn {i, n} -> {:capture, i, n} end),
      map(idx(), &{:release, &1}),
      map(tuple({idx(), who()}), fn {i, w} -> {:approve, i, w} end),
      map(tuple({idx(), who()}), fn {i, w} -> {:reject, i, w} end),
      map(integer(1..20), &{:accrue, &1}),
      event(),
      map(idx(), &{:retry, &1})
    ])
  end

  defp event do
    types = member_of(["settlement.completed", "settlement.failed"])
    nilable = one_of([constant(nil), amt()])

    map(tuple({integer(1..8), types, idx(), nilable}), fn {e, t, i, n} ->
      {:event, "ev#{e}", t, i, n}
    end)
  end

  defp other("cust:acme"), do: "cust:globex"
  defp other(_), do: "cust:acme"

  property "every invariant holds after every step of any operation sequence" do
    check all(ops <- list_of(op(), min_length: 1, max_length: 60), max_runs: 200) do
      {_, failures} = Enum.reduce(ops, {Book.new(), []}, &Check.step/2)
      assert failures == []
    end
  end

  property "applying the same keyed deposit or transfer twice changes nothing the second time" do
    check all(k <- key(), a <- acct(), n <- amt(), max_runs: 100) do
      {:ok, b, _} = Book.deposit(Book.new(), "seed", a, 500_000)
      once = Check.apply_op(b, {:transfer, k, a, other(a), min(n, 20_000), "ana"})
      twice = Check.apply_op(once, {:transfer, k, a, other(a), min(n, 20_000), "ana"})
      assert once.balances == twice.balances
      assert once.entries == twice.entries
    end
  end

  property "no customer can ever end up with available funds below zero" do
    check all(ops <- list_of(op(), min_length: 1, max_length: 60), max_runs: 200) do
      b = Enum.reduce(ops, Book.new(), &Check.apply_op(&2, &1))
      assert Enum.all?(Book.customers(), &(Book.available(b, &1) >= 0))
    end
  end

  property "a rejected operation leaves the book exactly as it was" do
    check all(n <- amt(), a <- acct(), max_runs: 50) do
      b = Book.new()
      assert {:error, :insufficient_funds} = Book.transfer(b, "x", a, other(a), n, "ana")
      assert Book.hold(b, "y", a, n) == {:error, :insufficient_funds}
    end
  end
end
