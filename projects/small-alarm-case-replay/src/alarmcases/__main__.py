import os

import uvicorn

from .report import work_week


def main() -> None:
    work_week()  # makes the week before the first visitor asks
    uvicorn.run("alarmcases.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    main()
