import "@hotwired/turbo-rails"
import { mountDonationForm } from "donation_form"

document.addEventListener("turbo:load", () => {
  const form = document.getElementById("donation-form")
  if (form) mountDonationForm(form)
})
