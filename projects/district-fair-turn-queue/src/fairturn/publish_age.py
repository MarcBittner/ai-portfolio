"""For AWS only: sends the age of the oldest waiting job to CloudWatch, which grows the workers on it."""

import os
import time

from .queues import oldest_waiting


def main():
    import boto3  # the "aws" extra; the demo image does not carry it

    cloudwatch = boto3.client("cloudwatch")
    while True:
        oldest = oldest_waiting()
        cloudwatch.put_metric_data(Namespace=os.environ["METRIC_NAMESPACE"], MetricData=[{
            "MetricName": "OldestJobAgeSeconds", "Unit": "Seconds", "StorageResolution": 1,
            "Value": max(0.0, time.time() - oldest) if oldest else 0.0,
        }])
        time.sleep(5)


if __name__ == "__main__":
    main()
