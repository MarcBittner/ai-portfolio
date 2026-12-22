const money = (cents) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" })

export function parseCents(text) {
  const match = /^\$?\s*(\d{1,7})(?:\.(\d{1,2}))?$/.exec(text.trim().replace(/,/g, ""))
  return match ? Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0")) : null
}

// Mirrors app/services/fee.rb.
export const totalCents = (amount, cover) => (cover ? Math.ceil(((amount + 30) * 1000) / 971) : amount)

export function mountDonationForm(form) {
  if (form.dataset.mounted) return
  form.dataset.mounted = "true"

  const field = (name) => form.elements.namedItem(name)
  const button = form.querySelector("[data-submit]")
  const status = form.querySelector("[data-status]")
  let key = crypto.randomUUID()
  let sent = null
  let busy = false

  const amount = () => {
    const other = field("other").value
    return other.trim() ? parseCents(other) : Number(field("preset").value) || null
  }

  const read = () => {
    const cents = amount()
    const cover = field("cover_fee").checked
    return {
      name: field("name").value,
      email: field("email").value,
      amount_cents: cents,
      expected_total_cents: cents && totalCents(cents, cover),
      frequency: field("frequency").value,
      cover_fee: cover,
      card: field("card").value
    }
  }

  // A key belongs to one gift: editing the gift starts a new one, retrying it does not.
  const gift = (data) => JSON.stringify([data.email.trim().toLowerCase(), data.amount_cents, data.frequency, data.cover_fee])

  const render = () => {
    const data = read()
    const every = { once: "", monthly: " a month", yearly: " a year" }[data.frequency]
    button.textContent = busy ? "Sending…" : data.amount_cents ? `Give ${money(data.expected_total_cents)}${every}` : "Give"
    button.disabled = busy
    form.querySelector("[data-fee]").textContent =
      data.amount_cents && data.cover_fee ? `(+${money(data.expected_total_cents - data.amount_cents)})` : ""
  }

  const showErrors = (errors) => {
    form.querySelectorAll("[data-error]").forEach((node) => {
      node.textContent = errors[node.dataset.error] || ""
      const input = field(node.dataset.error)
      if (input) input.setAttribute("aria-invalid", errors[node.dataset.error] ? "true" : "false")
    })
    const first = Object.keys(errors).find((name) => field(name) || name === "amount_cents")
    if (first) field(first === "amount_cents" ? "other" : first).focus()
  }

  const say = (kind, text, ...actions) => {
    status.className = `status ${kind}`
    const line = document.createElement("p")
    line.textContent = text
    status.replaceChildren(line, ...actions)
  }

  const action = (label, onClick) => {
    const node = document.createElement("button")
    node.type = "button"
    node.textContent = label
    node.addEventListener("click", onClick)
    return node
  }

  const retry = () => action("Try again", () => form.requestSubmit())

  const handle = (code, body) => {
    if (code === 200 || code === 201) {
      const link = document.createElement("a")
      link.href = body.manage_path || "/nonprofit"
      link.textContent = body.manage_path ? "Change or cancel this gift" : "See it in the nonprofit view"
      const again = code === 200 ? " This was already received, so you were not charged again." : ""
      say("good", `Thank you. Receipt ${body.receipt} for ${money(body.total_cents)}. Charges for this request: ${body.charges_for_key}.${again}`, link)
      document.querySelector("[data-raised]").textContent = money(body.raised_cents).replace(/\.\d\d$/, "")
      key = crypto.randomUUID()
    } else if (body.outcome === "declined") {
      key = crypto.randomUUID()
      say("bad", "The card was declined. Nothing was charged. Choose another card and give again.")
    } else if (body.outcome === "already_giving") {
      say("warn", body.errors.base, action("Give once instead", () => {
        form.querySelector('[name="frequency"][value="once"]').checked = true
        render()
        form.requestSubmit()
      }))
    } else if (code === 422) {
      showErrors(body.errors)
      say("bad", body.errors.base || "Check the highlighted fields.")
    } else if (code === 409) {
      key = crypto.randomUUID()
      say("warn", body.errors.base || "This gift changed since it was first sent. Give again.")
    } else {
      say("warn", "We could not confirm the gift. Trying again is safe: you will not be charged twice.", retry())
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault()
    if (busy) return
    const data = read()
    if (sent && sent !== gift(data)) key = crypto.randomUUID()
    sent = gift(data)
    busy = true
    render()
    showErrors({})
    say("", "")
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          "Idempotency-Key": key,
          "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]')?.content || ""
        },
        body: JSON.stringify(data),
        signal: AbortSignal.timeout(15000)
      })
      const body = await response.json().catch(() => ({}))
      handle(response.status, body)
    } catch {
      say("warn", "The connection dropped. Trying again is safe: you will not be charged twice.", retry())
    } finally {
      busy = false
      render()
    }
  })

  form.addEventListener("input", (event) => {
    if (event.target.name === "preset") field("other").value = ""
    if (event.target.name === "other" && event.target.value) form.querySelectorAll('[name="preset"]').forEach((r) => (r.checked = false))
    render()
  })
  render()
}
