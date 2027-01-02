import os

import uvicorn

from tenantstops import views

if __name__ == "__main__":
    views.counted()
    for first in views.choices():
        views.show(first)
    uvicorn.run("tenantstops.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
