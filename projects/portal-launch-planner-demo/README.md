# Portal launch planner

Five partners each want their own booking portal. For each part (branding, sign-on, payments, travel policy,
invoices, expense export) you choose: a one-off copy per partner, or one shared build. The planner shows who
launches by the promised week and what the copies cost in upkeep afterwards.

All partners, dates and effort figures are made up.

## Use
- Move the sliders for team size and time kept for production.
- Switch parts between one-off and shared, or press **Find the best mix** (it tries all 64).
- Move partners up or down when priorities change.
- Copy the decision note.

## Model
Partners are built one at a time in the listed order. Each needs 5 engineer-weeks of its own work plus its parts.
A shared part is built with the first partner that needs it, then costs a small setup per partner. Every live
one-off copy takes 0.12 engineer-weeks a week.

## Run
    pip install -e ".[dev]"
    uvicorn planner.api:app --port 8080
    pytest
