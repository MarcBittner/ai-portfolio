/* Embeddable intake widget, contract 1.x. A host page calls IntakeWidget.mount(element, options). */
(function () {
  "use strict";
  var h = React.createElement;

  function randomId() {
    return Array.from(crypto.getRandomValues(new Uint8Array(12)), function (b) { return b.toString(16).padStart(2, "0"); }).join("");
  }
  var session = sessionStorage.getItem("intake-session") || randomId();
  sessionStorage.setItem("intake-session", session);

  function api(path, options) {
    options = options || {};
    var headers = Object.assign({ "x-session": session }, options.headers);
    if (options.body) headers["content-type"] = "application/json";
    return fetch(path, { method: options.method || "GET", headers: headers, body: options.body && JSON.stringify(options.body) })
      .then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(Array.isArray(data.detail) ? data.detail.map(function (d) { return (d.loc[1] || "") + ": " + d.msg; }).join("; ") : data.detail);
          return data;
        });
      });
  }

  function Widget(props) {
    var empty = { chief_complaint: "", symptom_days: "", allergies: "", pharmacy: "", consent: false };
    var form = React.useState(empty), values = form[0], setValues = form[1];
    var sent = React.useState(null), error = React.useState(""), key = React.useRef(randomId()), busy = React.useState(false);

    function field(name, label, attrs) {
      return h("label", { className: "field" }, label, h("input", Object.assign({
        name: name, value: values[name],
        onChange: function (e) { var next = Object.assign({}, values); next[name] = e.target.value; setValues(next); }
      }, attrs)));
    }
    function submit(e) {
      e.preventDefault();
      var body = Object.assign({}, values, { symptom_days: values.symptom_days === "" ? null : Number(values.symptom_days) });
      if (!body.pharmacy) delete body.pharmacy;
      var missing = [["chief_complaint", "what brings you in"], ["symptom_days", "how many days"], ["allergies", "allergies"], ["consent", "your agreement"]]
        .filter(function (f) { return f[0] === "consent" ? !values.consent : String(values[f[0]]).trim() === ""; })
        .map(function (f) { return f[1]; });
      if (missing.length) { error[1]("Still needed: " + missing.join(", ") + "."); return; }
      busy[1](true); error[1]("");
      api("/api/encounters", { method: "POST", body: body, headers: { "idempotency-key": key.current } })
        .then(function (enc) { sent[1](enc); if (props.onSubmitted) props.onSubmitted(enc); })
        .catch(function (err) { error[1](err.message); })
        .finally(function () { busy[1](false); });
    }
    if (sent[0]) {
      var urgent = sent[0].urgency === "urgent";
      return h("div", { className: "widget", role: "status" },
        urgent ? h("p", { className: "banner bad" }, "This may be urgent. In a real clinic you would now be told to call emergency services, and a clinician would be paged.")
          : h("p", { className: "banner good" }, "Sent. A clinician will review your visit."),
        h("p", null, "Encounter " + sent[0].id + " is in the clinician queue as " + sent[0].urgency + "."),
        h("button", { onClick: function () { sent[1](null); setValues(empty); key.current = randomId(); } }, "Start another"));
    }
    return h("form", { className: "widget", onSubmit: submit, noValidate: true },
      h("button", { type: "button", className: "ghost", onClick: function () {
        setValues({ chief_complaint: "Short of breath since this morning", symptom_days: "1", allergies: "none", pharmacy: "", consent: true });
      } }, "Fill with a made-up patient"),
      field("chief_complaint", "What brings you in?", { maxLength: 200 }),
      field("symptom_days", "For how many days?", { type: "number", min: 0, inputMode: "numeric" }),
      field("allergies", "Allergies (write none if none)", { maxLength: 120 }),
      field("pharmacy", "Preferred pharmacy (optional)", { maxLength: 80 }),
      h("label", { className: "check" }, h("input", { type: "checkbox", checked: values.consent, onChange: function (e) { setValues(Object.assign({}, values, { consent: e.target.checked })); } }), "I agree to share this with the clinic"),
      error[0] && h("p", { className: "banner bad", role: "alert" }, error[0]),
      h("button", { disabled: busy[0] }, "Send to the clinic"));
  }

  window.IntakeWidget = {
    version: "1.4.0",
    Widget: Widget,
    api: api,
    mount: function (element, options) { ReactDOM.createRoot(element).render(h(Widget, options || {})); }
  };
})();
