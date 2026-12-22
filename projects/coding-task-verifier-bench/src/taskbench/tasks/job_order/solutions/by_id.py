def run_order(jobs):
    return [job_id for job_id, _ in sorted(jobs, key=lambda j: (-j[1], j[0]))]
