defmodule Core.Book do
  @moduledoc """
  The ledger as a pure value. Every operation takes a book and returns
  `{:ok, book, result}` or `{:error, reason}`; a rejected operation never changes the book.
  Money is integer cents. Entries are only ever appended.
  """

  @customers ~w(cust:acme cust:globex)
  @rate_bps 450
  @year_units 10_000 * 365
  @approval_over 200_00
  @daily_limit 500_00

  defstruct seq: 0,
            ids: %{},
            accounts: %{},
            balances: %{},
            entries: [],
            holds: %{},
            idem: %{},
            approvals: %{},
            exceptions: %{},
            seen_events: MapSet.new(),
            outbox: [],
            spent: %{},
            carry: %{}

  def approval_over, do: @approval_over
  def daily_limit, do: @daily_limit
  def rate_bps, do: @rate_bps

  def new do
    accounts =
      %{
        "cust:acme" => %{id: "cust:acme", name: "Acme Robotics operating", kind: :customer},
        "cust:globex" => %{id: "cust:globex", name: "Globex Ventures treasury", kind: :customer},
        "ext:processor" => %{
          id: "ext:processor",
          name: "External processor clearing",
          kind: :internal
        },
        "bank:interest" => %{id: "bank:interest", name: "Interest expense", kind: :internal}
      }

    %__MODULE__{accounts: accounts, balances: Map.new(accounts, fn {id, _} -> {id, 0} end)}
  end

  def customers, do: @customers

  def held(%__MODULE__{holds: holds}, account) do
    for {_, h} <- holds, h.account == account, h.status == :open, reduce: 0 do
      acc -> acc + h.amount - h.captured
    end
  end

  def available(book, account), do: Map.fetch!(book.balances, account) - held(book, account)

  def open_holds(book), do: for({id, %{status: :open}} <- book.holds, do: id) |> Enum.sort()

  def pending_approvals(book),
    do: for({id, %{status: :pending}} <- book.approvals, do: id) |> Enum.sort()

  def open_exceptions(book),
    do: for({id, %{status: :open}} <- book.exceptions, do: id) |> Enum.sort()

  def deposit(book, key, account, amount) do
    with :ok <- positive(amount),
         :ok <- known(book, account) do
      once(book, key, fn b ->
        post(b, key, [{"ext:processor", -amount}, {account, amount}], "deposit", "deposit.posted")
      end)
    end
  end

  def transfer(book, key, from, to, amount, requester) do
    with :ok <- positive(amount),
         :ok <- known(book, from),
         :ok <- known(book, to),
         :ok <- distinct(from, to) do
      once(book, key, fn b ->
        if amount > @approval_over do
          with {:ok, b, hold} <- place_hold(b, from, amount, "approval"),
               :ok <- within_limit(b, from, amount) do
            {id, b} = next_id(b, "A")

            approval = %{
              id: id,
              from: from,
              to: to,
              amount: amount,
              requester: requester,
              status: :pending,
              hold: hold.id,
              key: key,
              approver: nil
            }

            b = %{b | approvals: Map.put(b.approvals, id, approval)}
            b = emit(b, "approval.requested", %{approval: id, amount: amount})
            {:ok, b, %{status: "pending_approval", approval: id, hold: hold.id}}
          end
        else
          with :ok <- within_limit(b, from, amount),
               {:ok, b, res} <-
                 post(b, key, [{from, -amount}, {to, amount}], "transfer", "transfer.posted") do
            {:ok, spend(b, from, amount), Map.put(res, :status, "posted")}
          end
        end
      end)
    end
  end

  def decide(book, approval_id, approver, decision) when decision in [:approve, :reject] do
    case book.approvals[approval_id] do
      nil ->
        {:error, :unknown_approval}

      %{status: s} when s != :pending ->
        {:error, :already_decided}

      %{requester: r} when r == approver ->
        {:error, :four_eyes}

      a ->
        {:ok, b} = release_hold(book, a.hold)

        case decision do
          :reject ->
            a = %{a | status: :rejected, approver: approver}
            b = %{b | approvals: Map.put(b.approvals, a.id, a)}

            {:ok, emit(b, "approval.rejected", %{approval: a.id}),
             %{status: "rejected", approval: a.id}}

          :approve ->
            with :ok <- within_limit(b, a.from, a.amount),
                 {:ok, b, res} <-
                   post(
                     b,
                     "approval:" <> a.id,
                     [{a.from, -a.amount}, {a.to, a.amount}],
                     "approved transfer",
                     "transfer.posted"
                   ) do
              a = %{a | status: :approved, approver: approver}
              b = %{b | approvals: Map.put(b.approvals, a.id, a)}

              {:ok, spend(b, a.from, a.amount),
               Map.merge(res, %{status: "posted", approval: a.id})}
            end
        end
    end
  end

  def hold(book, key, account, amount) do
    with :ok <- positive(amount), :ok <- known(book, account) do
      once(book, key, fn b ->
        with {:ok, b, h} <- place_hold(b, account, amount, "authorization") do
          {:ok, emit(b, "hold.placed", %{hold: h.id, amount: amount}),
           %{status: "held", hold: h.id}}
        end
      end)
    end
  end

  def capture(book, hold_id, amount \\ nil) do
    case book.holds[hold_id] do
      nil ->
        {:error, :unknown_hold}

      %{status: s} when s != :open ->
        {:error, :hold_closed}

      h ->
        remaining = h.amount - h.captured
        amount = amount || remaining

        with :ok <- positive(amount),
             :ok <- if(amount <= remaining, do: :ok, else: {:error, :exceeds_hold}) do
          key = "capture:#{hold_id}:#{h.captured}"
          h = %{h | captured: h.captured + amount}
          h = if h.captured == h.amount, do: %{h | status: :captured}, else: h
          book = %{book | holds: Map.put(book.holds, h.id, h)}

          with {:ok, b, res} <-
                 post(
                   book,
                   key,
                   [{h.account, -amount}, {"ext:processor", amount}],
                   "settlement",
                   "hold.captured"
                 ) do
            {:ok, b,
             Map.merge(res, %{
               status: if(h.status == :captured, do: "settled", else: "partially_settled"),
               hold: h.id
             })}
          end
        end
    end
  end

  def release(book, hold_id) do
    case book.holds[hold_id] do
      nil ->
        {:error, :unknown_hold}

      %{status: s} when s != :open ->
        {:error, :hold_closed}

      _ ->
        {:ok, b} = release_hold(book, hold_id)
        {:ok, emit(b, "hold.released", %{hold: hold_id}), %{status: "released", hold: hold_id}}
    end
  end

  def accrue_interest(book, day) when is_binary(day) do
    Enum.reduce(@customers, {:ok, book, %{accrued: %{}}}, fn acct, {:ok, b, res} ->
      key = "interest:#{acct}:#{day}"

      if Map.has_key?(b.idem, key) do
        {:ok, b, res}
      else
        carry = Map.get(b.carry, acct, 0) + max(b.balances[acct], 0) * @rate_bps
        cents = div(carry, @year_units)
        b = %{b | carry: Map.put(b.carry, acct, rem(carry, @year_units))}

        if cents > 0 do
          {:ok, b, _} =
            post(
              b,
              key,
              [{"bank:interest", -cents}, {acct, cents}],
              "interest #{day}",
              "interest.accrued"
            )

          {:ok, %{b | idem: Map.put(b.idem, key, %{status: "accrued", cents: cents})},
           put_in(res, [:accrued, acct], cents)}
        else
          {:ok, %{b | idem: Map.put(b.idem, key, %{status: "accrued", cents: 0})}, res}
        end
      end
    end)
  end

  def apply_event(book, %{"id" => id, "type" => type} = ev) do
    if MapSet.member?(book.seen_events, id) do
      {:ok, book, %{status: "duplicate", event: id}}
    else
      book = %{book | seen_events: MapSet.put(book.seen_events, id)}
      hold_id = ev["hold_id"]

      case type do
        "settlement.completed" ->
          case capture(book, hold_id, ev["amount"]) do
            {:ok, b, res} ->
              {:ok, b, Map.put(res, :event, id)}

            {:error, reason} ->
              {:ok, open_exception(book, hold_id, id, "capture rejected: #{reason}"),
               %{status: "exception", event: id}}
          end

        "settlement.failed" ->
          {:ok, open_exception(book, hold_id, id, ev["reason"] || "processor declined"),
           %{status: "exception", event: id}}

        _ ->
          {:ok, book, %{status: "ignored", event: id}}
      end
    end
  end

  def apply_event(_book, _), do: {:error, :malformed_event}

  def resolve_exception(book, ex_id, action) when action in [:retry, :release] do
    case book.exceptions[ex_id] do
      nil ->
        {:error, :unknown_exception}

      %{status: s} when s != :open ->
        {:error, :already_resolved}

      ex ->
        result = if action == :retry, do: capture(book, ex.hold), else: release(book, ex.hold)

        case result do
          {:ok, b, res} ->
            ex = %{ex | status: :resolved, resolution: Atom.to_string(action)}

            {:ok, %{b | exceptions: Map.put(b.exceptions, ex_id, ex)},
             Map.put(res, :exception, ex_id)}

          {:error, reason} ->
            {:error, reason}
        end
    end
  end

  def deliver_round(book) do
    outbox =
      Enum.map(book.outbox, fn
        %{status: :pending} = e when e.attempts == 0 ->
          %{e | attempts: 1, last_error: "subscriber returned 503"}

        %{status: :pending} = e ->
          %{e | attempts: e.attempts + 1, status: :delivered, last_error: nil}

        e ->
          e
      end)

    %{book | outbox: outbox}
  end

  def statement(book, account, from_seq \\ 1) do
    mine = for e <- Enum.reverse(book.entries), e.account == account, do: e
    opening = for(e <- mine, e.seq < from_seq, reduce: 0, do: (acc -> acc + e.amount))
    lines = Enum.filter(mine, &(&1.seq >= from_seq))
    closing = opening + Enum.reduce(lines, 0, &(&1.amount + &2))

    %{
      account: account,
      opening: opening,
      lines: lines,
      closing: closing,
      balance: book.balances[account]
    }
  end

  def invariants(book) do
    entries = Enum.reverse(book.entries)

    sums =
      Enum.reduce(entries, %{}, fn e, m ->
        Map.update(m, e.account, e.amount, &(&1 + e.amount))
      end)

    by_tx = Enum.group_by(entries, & &1.tx, & &1.amount)
    seqs = Enum.map(entries, & &1.seq)

    [
      {"every transaction nets to zero", Enum.all?(by_tx, fn {_, a} -> Enum.sum(a) == 0 end)},
      {"all entries net to zero", Enum.sum(Enum.map(entries, & &1.amount)) == 0},
      {"stored balances equal the sum of the log",
       Enum.all?(book.balances, fn {a, b} -> b == Map.get(sums, a, 0) end)},
      {"no customer available balance below zero",
       Enum.all?(@customers, &(available(book, &1) >= 0))},
      {"no hold captured beyond its amount",
       Enum.all?(book.holds, fn {_, h} -> h.captured <= h.amount end)},
      {"log sequence is gapless and ordered", seqs == Enum.to_list(1..length(seqs)//1)},
      {"one transaction per idempotency key",
       for(e <- entries, e.key, uniq: true, do: {e.tx, e.key})
       |> Enum.map(&elem(&1, 1))
       |> then(&(&1 == Enum.uniq(&1)))}
    ]
  end

  defp once(book, key, fun) when is_binary(key) and key != "" do
    case book.idem[key] do
      nil ->
        case fun.(book) do
          {:ok, b, res} -> {:ok, %{b | idem: Map.put(b.idem, key, res)}, res}
          err -> err
        end

      res ->
        {:ok, book, Map.put(res, :replayed, true)}
    end
  end

  defp once(_, _, _), do: {:error, :idempotency_key_required}

  defp post(book, key, legs, memo, event) do
    {tx, book} = next_id(book, "T")

    {entries, balances, seq} =
      Enum.reduce(legs, {book.entries, book.balances, book.seq}, fn {acct, amt}, {es, bs, s} ->
        s = s + 1

        {[%{seq: s, tx: tx, account: acct, amount: amt, memo: memo, key: key} | es],
         Map.update!(bs, acct, &(&1 + amt)), s}
      end)

    book = %{book | entries: entries, balances: balances, seq: seq}

    if Enum.any?(@customers, &(available(book, &1) < 0)) do
      {:error, :insufficient_funds}
    else
      {:ok, emit(book, event, %{tx: tx, legs: length(legs)}), %{tx: tx}}
    end
  end

  defp place_hold(book, account, amount, purpose) do
    if account in @customers and available(book, account) < amount do
      {:error, :insufficient_funds}
    else
      {id, book} = next_id(book, "H")

      h = %{
        id: id,
        account: account,
        amount: amount,
        captured: 0,
        status: :open,
        purpose: purpose
      }

      {:ok, %{book | holds: Map.put(book.holds, id, h)}, h}
    end
  end

  defp release_hold(book, hold_id) do
    h = book.holds[hold_id]
    {:ok, %{book | holds: Map.put(book.holds, hold_id, %{h | status: :released})}}
  end

  defp open_exception(book, hold_id, event_id, reason) do
    {id, book} = next_id(book, "X")
    ex = %{id: id, hold: hold_id, event: event_id, reason: reason, status: :open, resolution: nil}

    emit(%{book | exceptions: Map.put(book.exceptions, id, ex)}, "exception.opened", %{
      exception: id
    })
  end

  defp emit(book, type, data) do
    {id, book} = next_id(book, "E")
    e = %{id: id, type: type, data: data, status: :pending, attempts: 0, last_error: nil}
    %{book | outbox: book.outbox ++ [e]}
  end

  defp next_id(book, prefix) do
    n = Map.get(book.ids, prefix, 0) + 1
    {"#{prefix}#{n}", %{book | ids: Map.put(book.ids, prefix, n)}}
  end

  defp within_limit(book, account, amount) do
    if account in @customers and Map.get(book.spent, account, 0) + amount > @daily_limit,
      do: {:error, :limit_exceeded},
      else: :ok
  end

  defp spend(book, account, amount),
    do: %{book | spent: Map.update(book.spent, account, amount, &(&1 + amount))}

  defp positive(a) when is_integer(a) and a > 0, do: :ok
  defp positive(_), do: {:error, :invalid_amount}

  defp known(book, a),
    do: if(Map.has_key?(book.accounts, a), do: :ok, else: {:error, :unknown_account})

  defp distinct(a, a), do: {:error, :same_account}
  defp distinct(_, _), do: :ok
end
