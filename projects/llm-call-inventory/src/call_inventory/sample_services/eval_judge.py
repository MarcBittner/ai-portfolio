import json

import boto3

JUDGE_MODEL = "anthropic.claude-3-5-sonnet-20241022-v2:0"

bedrock = boto3.client("bedrock-runtime")


def judge(rubric: str, model_answer: str):
    body = json.dumps({"messages": [{"role": "user", "content": f"{rubric}\n{model_answer}"}]})
    return bedrock.invoke_model(modelId=JUDGE_MODEL, body=body)
