"""Ask the model once about each sample mail and keep its answer. Run when a sample mail changes."""

import json
import subprocess

from shortpay.mail import DATA, checked, digest, samples


def main():
    prompt = (DATA / "prompt.txt").read_text()
    out = {}
    for sample in samples():
        reply = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
            input=prompt + sample["text"], capture_output=True, text=True, check=True).stdout.strip()
        answer = json.loads(reply.removeprefix("```json").removeprefix("```").removesuffix("```"))
        if not checked(answer, sample["text"]):
            raise SystemExit(f"the check rejects the answer for {sample['title']}: {reply}")
        out[digest(sample["text"])] = answer
        print(sample["title"], answer)
    (DATA / "recorded.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
