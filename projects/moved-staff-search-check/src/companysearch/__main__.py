import os
import sys


def main():
    if sys.argv[1:2] == ["export"] and len(sys.argv) == 3:
        from .export import export

        print(f"wrote {export(sys.argv[2])} files and metadata.jsonl")
        return
    import uvicorn

    uvicorn.run("companysearch.api:app", host="0.0.0.0", port=int(os.environ.get("PORT") or 8080))


if __name__ == "__main__":
    main()
