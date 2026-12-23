# student-outcomes-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://student-outcomes-pipeline-demo.tanglement.dev

![pipeline health screen with a late attendance source](docs/screenshot.png)

A team that teaches students reads its completion, attendance and follow-on numbers every morning. One silent or broken data feed can make them wrong without anyone noticing. This demo checks each feed, keeps a dashboard at its last good numbers when its input fails, and limits what staff and AI tools can see about a student. All data is invented.

## Try it

1. Open the page. **Pipeline health** shows *Held at the last good numbers: Attendance and completion*, and the **attendance** source is marked PROBLEM. If the app was asleep, the first load takes about a minute.
2. In **Incident to try** pick **Clearinghouse file renamed a column** and press **Run pipeline**. College enrollment is now held, and the dbt tests table lists the model that failed to build.
3. Pick **No incident** and press **Run pipeline**. The banner reads *All four dashboards published.*
4. Open **Student outcomes** to see completion, attendance, college enrollment, employment and the matching of the enrollment file.
5. Open **Data access**. Leave **Role** on **AI assistant**, choose **List of students** and press **Send request**: it is refused. Change **Role** to **Instructor** and press **Send request** again: names appear, without email or birth date.

## Why it is built this way

- A failed feed holds only the dashboards built from it. The rest still update, so one late file does not stop the morning.
- A record that could belong to two students is sent to a person, never guessed.
- People and AI tools pick from fixed request types and never write SQL, so the privacy rules cannot be worked around. Small groups are hidden and students who opted out are left off lists.
- dbt compiles the models when the image is built and the app runs that SQL, so the running app stays small.

## Technical details

- SQL models and tests in a dbt project (staging, dimension, facts, marts), Python 3.11, Streamlit.
- DuckDB stands in for the cloud warehouse. The source connectors are simulated: the extracts are generated in code.
- Each visitor gets a private in-memory database with 1,200 students.
- Source checks cover age, row count and columns. dbt tests cover uniqueness, nulls, accepted values and relationships.
- CI runs a real `dbt build` on a clean load, tests each incident and the access rules, and drives the app with Streamlit's test runner.
- Not included: sign-in (the role is chosen on screen), a scheduler, and protection against comparing several totals to work out a hidden one.

```sh
docker build -t student-outcomes-pipeline . && docker run -p 8080:8080 student-outcomes-pipeline
```
