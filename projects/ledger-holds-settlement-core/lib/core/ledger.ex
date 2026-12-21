defmodule Core.Ledger do
  @moduledoc "Serializes every write to the book through one process; reads come from an ETS snapshot."
  use GenServer

  @table :core_snapshot

  def start_link(opts \\ []),
    do: GenServer.start_link(__MODULE__, :ok, Keyword.put_new(opts, :name, __MODULE__))

  def call(fun) when is_function(fun, 1), do: GenServer.call(__MODULE__, {:run, fun})
  def reset, do: GenServer.call(__MODULE__, :reset)
  def book, do: :ets.lookup_element(@table, :book, 2)

  @impl true
  def init(:ok) do
    :ets.new(@table, [:named_table, :protected, read_concurrency: true])
    {:ok, publish(Core.Book.new())}
  end

  @impl true
  def handle_call({:run, fun}, _from, book) do
    case fun.(book) do
      {:ok, new, result} -> {:reply, {:ok, result}, publish(new)}
      {:error, reason} -> {:reply, {:error, reason}, book}
    end
  end

  def handle_call(:reset, _from, _book), do: {:reply, :ok, publish(Core.Book.new())}

  defp publish(book) do
    :ets.insert(@table, {:book, book})
    book
  end
end
