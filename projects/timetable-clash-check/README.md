# Timetable clash check

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Next year's timetable: which students cannot get the courses they asked for, and which change helps?
The school, its students and its teachers are made up.

Live: https://timetable-clashes.demo.tanglement.ai

## Try it

1. Press **Find the clashes**. 600 students are seated into 155 classes; the page counts who is left short and draws the classes that fight.
2. Press a line to read about the students behind it.
3. Press a ready change. Before taking it you see how many students have every course before and after, who would lose a course, and which teacher would go over the limit. **Take this change** or **Leave it**. Each change is recorded and can be undone; if a later change rests on it, the page says which and does nothing.
4. Below: **Check tonight's update** runs a changed seating program on five saved made-up schools. It seats more students, and an independent checker stops it: some students would sit in two classes at once.

## How it works

- `app/seat.py` seats each student by trying the choices (most requests, no two classes in one period, no class over size), then moves other students only when they keep every course.
- A class offered once is the hardest to fit, which is why PowerSchool's scheduler places "singletons" first ([course rank](https://ps.powerschool-docs.com/pssis-admin/latest/course-rank)). The page's cause figure comes from those classes.
- After a change, students whose classes still work keep them, so a better total cannot be bought by reshuffling someone else. The same students are compared one by one before and after.
- The browser holds the list of changes and the server replays it, so two visitors never see each other's changes. There is no database and no language model.
- The release check compares the old and new program's answers before release ([A/B diff tests, Software Engineering at Google, ch. 14](https://abseil.io/resources/swe-book/html/ch14.html)) and adds `app/checker.py`, which shares no code with the seating program. Each of its five rules has a test with a faulty result that only that rule catches. The three versions in `app/versions/` differ by search rounds and, in tonight's, by one wrong line.

## How good is the seating

`tests/test_exact.py` compares it with an exact solver (OR-Tools, a test dependency only) on five made-up schools of 90 students. On seated requests the largest gap: 11 of 613. On the school the page shows, measured once, the exact answer seats 4162 requests and this program 4161.

Limits: one term, no double periods, no rooms, no student priorities; a class's size is the only room limit. It is a demonstration, not a scheduling product.

## Run it

```sh
pip install -e ".[dev]"
uvicorn app.main:app --port 8080
pytest
```

`scripts/make_schools.py` writes the five schools again from their seeds.
