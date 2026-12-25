# Claims

- "The pick is checked before pricing." | app/services/quote_workflow.rb:30 | ProposalVerifierTest and the simulated faulty model on the live page: nothing priced
- "The description needs two words linked to it." | app/services/proposal_verifier.rb:15 | vague sample on the live page: Needs an agent
- "Two words can be there while the pick is wrong: a firm that washes bread and cake ovens passes as a bakery." | app/services/proposal_verifier.rb:3 | rails runner with the keyword reader: quoted, bakery
- "A doubtful pick waits for a person." | app/services/quote_workflow.rb:30 | vague sample: not priced until Confirm class and price
- "The choice is not checked against the description, and there is no sign-in." | app/services/quote_workflow.rb:35 | confirmed IT consulting on the live page for a business that does not mention it
- "Prices come from code and a rate table." | app/services/rating.rb:29 | rating tests; How this was rated on the live page
- "A repeated bind with the same key returns the same policy." | app/services/binder.rb:11 | POST bind twice with key k: 201 then 200, same number; other quote with k: 409
- "A failed model call can hand over to a keyword reader." | app/services/quote_workflow.rb:56 | WorkflowTest down model; rails runner with non JSON reply
- "Some other failures are not handled and end in a server error." | app/services/model_classifier.rb:20 | second reader: stub closed the connection, EOFError
- "Press AI components to see the three states a classification card can be in." | app/controllers/gallery_controller.rb:6 | live page shows three cards
- "A carrier can decline for a class or state it does not write, more than 2 prior claims, revenue above $5,000,000, or a roofer with under 3 years." | config/catalog.yml:62 | read rating.rb and catalog
- "a bound submission cannot be bound again or reclassified, and a quote expires after 30 days" | app/services/binder.rb:30 | bind with a second key: 409; ApiTest reclassify bound: 409
- "Binding limits: a bound submission cannot be bound again or reclassified, and a quote expires after 30 days." | app/services/binder.rb:30 | bind with a second key: 409; ApiTest reclassify bound: 409
- "When the pick passes its checks, two carriers give a price and one declines with a reason." | config/catalog.yml:28 | live bakery sample: two prices, Cedar Specialty declined
- "Set up with Ruby 3.3." | .ruby-version:1 | bundle install and tests with Ruby 3.3.6
- "The page is then at http://localhost:8080." | config/puma.rb:2 | server started with -p 8080

## Not run

- `bundle install` used a gem folder outside the project. The Docker build was not run.
- The Try it steps were clicked through on the live address.

## Pictures

Pending.

## Unsure

Nothing.
