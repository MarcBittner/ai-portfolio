# What can a data pipeline reach in production?

**Live demo: [prod-read-access-review.demo.tanglement.ai](https://prod-read-access-review.demo.tanglement.ai)**

A request to read some columns of one hospital's data goes in. Out comes the change as Terraform and SQL, and for each
thing the new access could do, whether it can, and which of IAM, network or database rules stops it. Editing the IAM
policy moves the answers and the check stops the change.

The database answers come from PostgreSQL 17, in a transaction that is rolled back. The IAM answers come from a small
evaluator following AWS's published order. No AWS account is involved and all data is made up.

Test: `DATABASE_URL=postgres://... pytest`. The image carries its own PostgreSQL and listens on 8080.
