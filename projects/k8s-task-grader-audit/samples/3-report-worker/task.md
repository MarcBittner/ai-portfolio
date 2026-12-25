The report worker is killed for using too much memory

The pods of Deployment `worker` in namespace `reports` are killed again and again. Give the container `worker` a memory limit of 1024Mi and a memory request of 256Mi. Both replicas must be ready. Leave the container `shipper` as it is.
