import "@hotwired/turbo-rails"
import { Application } from "@hotwired/stimulus"
import ClipboardController from "controllers/clipboard_controller"
import PagerController from "controllers/pager_controller"

const application = Application.start()
application.register("clipboard", ClipboardController)
application.register("pager", PagerController)
