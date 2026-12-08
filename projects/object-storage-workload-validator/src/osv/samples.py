SAMPLES = [
    {"id": "ai", "title": "1. Training checkpoints and datasets",
     "text": "We train on a GPU cluster and write a 120 GB checkpoint every 30 minutes, which has to be uploaded as multipart. "
             "Datasets are 2 PB in 64 MB shards read with byte range reads at up to 80 GB/s peak, with listing per prefix for epoch sampling. "
             "Training code is PyTorch using boto3. Growth is 60% a year. Model artifacts need versioning so we can roll back a bad run."},
    {"id": "backup", "title": "2. Backup vendor with immutability",
     "text": "A backup vendor writes 3 PB of immutable backups as 16 MB objects through rclone. 90-day retention with object lock, "
             "lifecycle rules to expire old restore points, and a ransomware recovery drill to restore 200 TB within 48 hours. "
             "Server-side encryption must use our own KMS key."},
    {"id": "media", "title": "3. Media archive migration",
     "text": "We are migrating 800 TB, about 60 million media objects of 13 MB each, from another S3-compatible store using rclone. "
             "Delivery uses presigned URLs and byte range reads for video seeking. Listing 10k objects per prefix must stay fast. "
             "We need a cutover with a rollback and a plan for the delta."},
]
