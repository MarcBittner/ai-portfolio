import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  start(event) {
    const button = event.submitter
    if (!button) return
    // Disabling inside the submit event would drop the button's name from the form data.
    setTimeout(() => { button.disabled = true; button.textContent = "Working..." })
  }
}
