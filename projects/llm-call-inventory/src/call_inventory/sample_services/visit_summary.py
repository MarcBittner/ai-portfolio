import os

from openai import OpenAI

client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])


def summarize_visit(clinician_notes: str, patient_id: str):
    return client.chat.completions.create(
        model=os.getenv("SUMMARY_MODEL", "gpt-4o"),
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": f"{patient_id}: {clinician_notes}"}],
    )
