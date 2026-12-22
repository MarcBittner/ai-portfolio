# Dead-letter queue and redrive
A message goes to the dead-letter queue after three receives that all fail. It stays there until someone acts.
What to do: read the error on the message, fix the cause, then redrive the message to its source queue. Redriving before the fix sends it straight back.
