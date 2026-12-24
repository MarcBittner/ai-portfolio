import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  static targets = ["previous", "next"]

  connect() {
    this.onKey = (event) => {
      if (event.target.matches("input, textarea")) return
      if (event.key === "ArrowLeft" && this.hasPreviousTarget) this.previousTarget.requestSubmit()
      if (event.key === "ArrowRight" && this.hasNextTarget) this.nextTarget.requestSubmit()
    }
    document.addEventListener("keydown", this.onKey)
  }

  disconnect() {
    document.removeEventListener("keydown", this.onKey)
  }
}
