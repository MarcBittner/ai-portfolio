import SwiftUI
import UIKit

/// UIKit, because the amount field needs the decimal pad, focus on appear and a length cap per keystroke.
struct AmountField: UIViewRepresentable {
    @Binding var text: String

    func makeUIView(context: Context) -> UITextField {
        let field = UITextField()
        field.keyboardType = .decimalPad
        field.font = .systemFont(ofSize: 40, weight: .bold)
        field.placeholder = "0.00"
        field.accessibilityLabel = "Amount"
        field.delegate = context.coordinator
        field.addTarget(context.coordinator, action: #selector(Coordinator.changed), for: .editingChanged)
        DispatchQueue.main.async { field.becomeFirstResponder() }
        return field
    }

    func updateUIView(_ field: UITextField, context: Context) {
        if field.text != text { field.text = text }
    }

    func makeCoordinator() -> Coordinator { Coordinator(text: $text) }

    final class Coordinator: NSObject, UITextFieldDelegate {
        private let text: Binding<String>
        init(text: Binding<String>) { self.text = text }

        @MainActor @objc func changed(_ field: UITextField) { text.wrappedValue = field.text ?? "" }

        func textField(_ field: UITextField, shouldChangeCharactersIn range: NSRange, replacementString string: String) -> Bool {
            ((field.text ?? "") as NSString).replacingCharacters(in: range, with: string).count <= 10
        }
    }
}
