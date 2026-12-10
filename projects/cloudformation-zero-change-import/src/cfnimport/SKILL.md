---
name: cfn-to-terraform-import
description: Move a CloudFormation stack into Terraform without changing anything that is running. Use when asked to migrate, convert or import a stack.
---

# Move a stack into Terraform

The goal is a plan that imports everything and changes nothing. Improvements come later, as separate reviewed changes.

1. Save the deployed template and a describe of every resource in it (read-only credentials are enough).
2. Run `python -m cfnimport template.yaml running.json > imports.tf`.
3. Exit 2: stop. Something would be destroyed and recreated. Report which attribute forces it.
4. Exit 1: re-run with `--adopt` so the code says what is running, and list every adopted value in the pull request.
5. Run `terraform plan`. Continue only if it says 0 to add, 0 to change, 0 to destroy. The tool predicts the plan; Terraform's answer is the one that counts.
6. A person approves and applies the import.
7. Update the stack with `DeletionPolicy: Retain` on every imported resource. Only then remove them from the stack.

Never: apply a plan that shows changes, delete a stack before step 7, copy a password into code, or replace a custom resource without asking its owner.
