"""Write every prompt the graph makes for the 60 faults: what the two models were given, word for word."""

import json

from faultpart import graph, readers


def main():
    prompts = {}

    async def collect(size, prompt):
        prompts[readers.digest(prompt)] = prompt
        return '{"part": null}'

    for n in range(1, 61):
        graph.run(n, "small", read=collect)
    (readers.DATA / "prompts.json").write_text(json.dumps(prompts, indent=1) + "\n")
    print(len(prompts), "prompts")


if __name__ == "__main__":
    main()
