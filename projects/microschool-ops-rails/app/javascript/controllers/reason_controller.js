import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  static targets = ["input", "submit", "count"]
  static values = { min: Number }

  check() {
    const n = this.inputTarget.value.trim().length
    this.submitTarget.disabled = n < this.minValue
    this.countTarget.textContent = n < this.minValue ? `${n}/${this.minValue}` : ""
  }
}
