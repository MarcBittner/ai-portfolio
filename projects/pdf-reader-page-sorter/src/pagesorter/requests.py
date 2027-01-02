"""The two CreateDataSource requests for the chosen way, and which file goes into which folder.

Nothing is sent. The field names are those of the CreateDataSource description that ships with botocore;
the test checks both requests against it.
"""

from pagesorter import run, sorting

BUCKET = "arn:aws:s3:::example-papers-bucket"
KNOWLEDGE_BASE = "EXAMPLE123"


def _request(name, folder, parsing=None):
    request = {
        "knowledgeBaseId": KNOWLEDGE_BASE,
        "name": name,
        "dataSourceConfiguration": {
            "type": "S3",
            "s3Configuration": {"bucketArn": BUCKET, "inclusionPrefixes": [folder]},
        },
    }
    if parsing:
        request["vectorIngestionConfiguration"] = {"parsingConfiguration": parsing}
    return request


def _name(doc, numbers, count):
    if len(numbers) == count:
        return f"{doc}.pdf"
    return f"{doc}_pages-{'-'.join(str(n + 1) for n in numbers)}.pdf"


def build(mode):
    ai, free = [], []
    for doc, pages in run.load("pages").items():
        results = sorting.sort_document(pages)
        ai_files, free_files = run.files_for(mode, results)
        ai += [_name(doc, f, len(pages)) for f in ai_files]
        for numbers in free_files:
            kept = [n for n in numbers if results[n]["reader"] != "person"]
            if kept:
                free.append(_name(doc, kept, len(pages)))
    return {
        "note": "Not sent to AWS. Replace the knowledge base id and the bucket before use.",
        "create_data_source_requests": [
            _request("papers-default-reader", "free-reader/"),
            _request(
                "papers-data-automation",
                "ai-reader/",
                {
                    "parsingStrategy": "BEDROCK_DATA_AUTOMATION",
                    "bedrockDataAutomationConfiguration": {"parsingModality": "MULTIMODAL"},
                },
            ),
        ],
        "files": {"free-reader/": free, "ai-reader/": ai},
    }
