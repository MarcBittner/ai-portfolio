# 0003 Money rules

Status: accepted

- Integer cents only. No floats anywhere in the book.
- Transfers over $200 place a hold on the sender and wait for a second person; the requester cannot approve their own request. The daily outgoing limit is $500 per account and is checked at request time and again at approval time.
- A partial capture settles part of a hold and keeps the rest held; releasing closes what is left.
- Interest accrues daily at 4.50% APR. The sub-cent remainder is carried per account, so a small balance still earns its cent and nothing is rounded away. Each account and day posts once.
- Inbound processor webhooks are accepted only with a valid HMAC-SHA256 signature over the raw body and are applied once per event id. A settlement that cannot be applied becomes an exception for a person to retry or release; it never crashes the request.
