# Claims that use an absolute word

- "The model cannot set the secret, and passwords written the usual way are removed from the note before it is sent." | src/Workbench/Drafting.cs:19 | unit test A_grounded_draft_is_accepted_and_the_password_never_reaches_the_model; a password written without the words password, token, secret or API key is not caught, which the claim's limit states
