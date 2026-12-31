import os

import uvicorn

from agreegate import agreement

if __name__ == "__main__":
    # Count every possible state once, so the first visitor does not wait.
    agreement.need_to_send_back(1.0)
    uvicorn.run("agreegate.app:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
