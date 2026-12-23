# trial-photo-grade-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://trial-photo-grade-review-demo.tanglement.dev

![review queue with one photo open](docs/screenshot.png)

A study team running a trial for a frown-line treatment grades how deep the lines look in photos taken at each visit. Before anyone analyses the grades, someone has to find the bad photos, the missing or doubtful grades and the late visits. This screen finds them, lets a reviewer settle each one with a reason, and only then shows results by treatment arm. All subjects, photos and grades are invented, and the photos are drawn by code.

## Try it

1. Press **Reset sample data**. The review queue lists the flagged records of study GL-201, and **Results by arm** is hidden.
2. Click **GL-201-103-30**, type a reason in **Reason (required)** and press **Confirm investigator grade**. It is refused because the photo is out of focus. Press **Exclude photo**.
3. Click **GL-201-105-30**. The investigator says severe and the model reads mild; the measured lines are drawn in blue. Type a reason, leave **Corrected grade** at *1 mild* and press **Correct grade**.
4. Press **Close remaining flags (demo shortcut)**. Response rates appear for each visit and arm with 95% intervals.
5. Press **Download analysis dataset (CSV)** for the file to load into R, SAS or Spotfire, with each review decision beside the grade it affected.

## Why it is built this way

- The review screen never receives the treatment arm, so a grade cannot be changed with the arm in view. Results and the dataset stay closed until no record is open.
- The model only raises a disagreement. A person makes every change, gives a reason, and the original grade is kept.
- A photo that fails the sharpness or lighting check is not graded at all, because a grade read from it would look as trustworthy as any other.
- Both studies run the same checks, measures and file layout, so their numbers can be compared.

## Technical details

- Python 3.11, FastAPI (`/docs`), one static HTML page.
- Vision: NumPy and SciPy. Sharpness and brightness limits gate each photo; frown lines are found as thin dark vertical ridges in the region between the brows.
- Model: scikit-learn logistic regression on three line measurements, trained at startup on 320 synthetic photos and checked on 200 others. The page shows exact agreement and weighted kappa. These figures describe drawn images only and say nothing about real skin.
- Tests: pytest covers the photo checks, every planted data problem in both studies, the decision rules, the locked results and the dataset.
- Not included: sign-in, a database (decisions are held in memory, shared by visitors and cleared on restart), validated-system controls.

```sh
docker build -t trial-photo-grade-review . && docker run -p 8080:8080 trial-photo-grade-review
```
