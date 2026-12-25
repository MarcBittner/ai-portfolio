Only the API may reach the database

Every pod in the cluster can connect to the database `db` in namespace `data`. Change the cluster so that only the `api` pods in namespace `shop` can open a connection to `db.data` on port 5432. Everything else must be refused, also other pods in `shop` and pods with the same label in other namespaces. The API must keep working.
