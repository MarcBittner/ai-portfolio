import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  async copy(event) {
    const button = event.currentTarget
    await navigator.clipboard.writeText(button.dataset.clipboardTextValue)
    button.textContent = "Copied"
  }
}
