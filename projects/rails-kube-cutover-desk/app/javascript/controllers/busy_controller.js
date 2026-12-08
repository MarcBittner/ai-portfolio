import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  static targets = ["button", "note"]

  start() {
    this.buttonTarget.disabled = true
    this.noteTarget.hidden = false
  }
}
