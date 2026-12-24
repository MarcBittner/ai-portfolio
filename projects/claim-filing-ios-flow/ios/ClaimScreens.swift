import ClaimCore
import SwiftUI

struct ClaimScreens: View {
    @Bindable var model: ClaimModel

    var body: some View {
        NavigationStack {
            Form {
                switch model.state.screen {
                case .form: entry
                case .review: review
                case .sent: sent
                case .waiting: waiting
                case .rejected: rejected
                }
            }
            .navigationTitle("File a claim")
            .disabled(model.busy)
            .overlay { if model.busy { ProgressView() } }
        }
        .task { await model.flush() }
    }

    @ViewBuilder private var entry: some View {
        Section("What happened?") {
            TextField("Describe the damage", text: $model.form.description, axis: .vertical)
                .lineLimit(3...6)
            Button("Draft the form") { Task { await model.draft() } }
        }
        Section("Details") {
            Picker("Cause", selection: $model.form.cause) {
                Text("Choose").tag("")
                ForEach(Cause.allCases, id: \.self) { Text($0.rawValue.capitalized).tag($0.rawValue) }
            }
            TextField("Where", text: $model.form.room)
            TextField("When", text: $model.form.when)
            amount
        }
        ForEach(model.state.notes + model.state.errors, id: \.self) { Text($0).foregroundStyle(.orange) }
        Button("Review claim") { Task { await model.review() } }
    }

    @ViewBuilder private var amount: some View {
        #if canImport(UIKit)
        AmountField(text: $model.form.amount).frame(minHeight: 44)
        #else
        TextField("Estimated cost", text: $model.form.amount)
        #endif
    }

    @ViewBuilder private var review: some View {
        LabeledContent("Cause", value: model.form.cause.capitalized)
        LabeledContent("Where", value: model.form.room)
        LabeledContent("When", value: model.form.when)
        LabeledContent("Estimated cost", value: model.form.amount)
        Button("Submit claim") { Task { await model.submit() } }
        Button("Edit") { Task { await model.edit() } }
    }

    @ViewBuilder private var sent: some View {
        LabeledContent("Claim number", value: model.state.claim?.claimNumber ?? "")
        Button("New claim") { Task { await model.startOver() } }
    }

    @ViewBuilder private var waiting: some View {
        Text(model.state.message)
        Button("Send now") { Task { await model.flush() } }
    }

    @ViewBuilder private var rejected: some View {
        Text(model.state.message)
        Button("Edit claim") { Task { await model.edit() } }
    }
}
