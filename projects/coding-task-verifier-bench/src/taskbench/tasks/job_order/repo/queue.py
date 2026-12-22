def run_order(jobs):
    """jobs: list of [job_id, priority] in submission order. Return job ids in run order."""
    return [job_id for job_id, _ in jobs]
