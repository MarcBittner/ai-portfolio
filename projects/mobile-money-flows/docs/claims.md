# Claims

- "One key per reviewed transfer." | Sources/MoneyCore/AppFlow.swift:121 | live: offline then Try again gave a second debit only for the second transfer
- "A lost reply is a question." | Sources/MoneyCore/AppFlow.swift:192 | live: reply lost, request list showed the lookup, one debit
- "The transfer is saved before it is sent." | Sources/MoneyCore/AppFlow.swift:123 | read the confirm branch
- "The assistant only drafts." | Sources/MoneyCore/Assistant.swift:13 | live: sentence filled the form, nothing sent until confirm
- "Press **Continue**, type `246810` in **6-digit code** and press **Verify**. You see a balance of $2,483.00." | Sources/MoneyCore/Bank.swift:20 | live: $2,483.00
- "Press **Send another**, pick Ben in **Pay**, enter 12.50 in **Amount** and press **Review**. Choose **Offline** and press **Confirm and send**: it says \"Not sent\". Choose **Good** and press **Try again**: the ledger shows 2." | Sources/MoneyCore/AppFlow.swift:176 | live: walked, 2 debits

## Not run

- swift test and the server build: no linker for Swift on this machine.
- The Docker commands, and the files in ios/.

## Pictures

- pending

## Unsure

- none
