import MoneyCore
import SwiftUI

struct ScreenView: View {
    let app: Snapshot
    let send: (Intent) -> Void

    @State private var name = ""
    @State private var phone = ""
    @State private var code = ""
    @State private var sentence = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if let message = app.message {
                Text(message).padding().background(.yellow.opacity(0.2), in: RoundedRectangle(cornerRadius: 10))
            }
            content
            Spacer()
        }
        .padding()
        .buttonStyle(.borderedProminent)
        .textFieldStyle(.roundedBorder)
    }

    @ViewBuilder private var content: some View {
        switch app.screen {
        case .welcome:
            title("Open your account")
            TextField("Full name", text: $name).textContentType(.name)
            TextField("Mobile number", text: $phone).textContentType(.telephoneNumber).keyboardType(.phonePad)
            Button("Continue") { send(.register(name: name, phone: phone)) }
        case .verify:
            title("Enter your code")
            TextField("6-digit code", text: $code).textContentType(.oneTimeCode).keyboardType(.numberPad)
            Button("Verify") { send(.verify(code: code)) }
        case .home:
            Text("Hello \(app.name)")
            Text(app.balance).font(.largeTitle.bold())
            Text("\(app.points) reward points").foregroundStyle(.secondary)
            Button("Send money") { send(.startTransfer) }
            Button("My card") { send(.openCard) }
            TextField("send 40 to Aina for dinner", text: $sentence)
            Button("Fill in for me") { send(.ask(sentence)) }
        case .compose:
            ComposeView(payees: app.payees, start: app.draft, send: send)
        case .review:
            title("Check before you send")
            summary
            Button("Confirm and send") { send(.confirm) }
            Button("Edit") { send(.edit) }
        case .sending:
            waiting("Sending")
        case .checking:
            waiting("Checking with the bank")
        case .unknown:
            title("Not confirmed yet")
            summary
            Button("Check again") { send(.checkAgain) }
        case .sent:
            title("Sent")
            summary
            Text("Reference \(app.reference ?? "")")
            Button("Done") { send(.home) }
            Button("Send another") { send(.startTransfer) }
        case .failed:
            title("Not sent")
            summary
            Button("Try again") { send(.retry) }
            Button("Edit") { send(.edit) }
            Button("Cancel") { send(.home) }
        case .signIn:
            title("Sign in again")
            summary
            Button("Use Face ID") { send(.signIn) }
        case .card:
            title("My card")
            Toggle("Frozen", isOn: Binding(get: { app.cardFrozen }, set: { send(.setCardFrozen($0)) }))
                .disabled(app.cardBusy)
            Button("Back") { send(.home) }
        }
    }

    private func title(_ text: String) -> some View { Text(text).font(.title2.bold()) }

    @ViewBuilder private var summary: some View {
        Text("$\(app.draft.amount)").font(.largeTitle.bold())
        Text("to \(app.draft.payee)")
    }

    private func waiting(_ text: String) -> some View {
        VStack { ProgressView(); title(text) }.frame(maxWidth: .infinity)
    }
}

private struct ComposeView: View {
    let payees: [String]
    let send: (Intent) -> Void
    @State private var draft: Draft

    init(payees: [String], start: Draft, send: @escaping (Intent) -> Void) {
        self.payees = payees
        self.send = send
        _draft = State(initialValue: start)
    }

    var body: some View {
        Text("Send money").font(.title2.bold())
        Picker("Pay", selection: $draft.payee) {
            Text("Choose a person").tag("")
            ForEach(payees, id: \.self) { Text($0).tag($0) }
        }
        AmountField(text: $draft.amount).frame(height: 52)
        TextField("Note (optional)", text: $draft.note)
        Button("Review") { send(.review(draft)) }
        Button("Cancel") { send(.home) }
    }
}
