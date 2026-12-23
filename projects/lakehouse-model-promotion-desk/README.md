# lakehouse-model-promotion-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lakehouse-model-promotion-desk-demo.tanglement.dev

![release desk screen](docs/screenshot.png)

A parcel carrier can phone one customer in five before the van leaves, to warn them the parcel may be late. A model chooses who to phone. A new hub opens and the model starts missing late parcels. This desk shows what changed, trains a replacement, and only lets it go live if it passes four tests. The carrier and all its data are invented.

## Try it

1. Press **Reset**, then press **Load next week** four times, to week 14. **Live model result** falls to 34%, and **Drift since training** marks run distance and the new hub as drifted.
2. Choose **Last 4 weeks, plus the delivery scan delay**, press **Train challenger**, then **Run release gates**. It scores far higher and is still blocked: the scan delay is only known after the van has left.
3. Choose **Original weeks 2 to 8, refitted**, train and run the gates again. Retraining on old weeks fails.
4. Choose **Last 4 weeks, with hub features**, train and run the gates. All four pass and **Note for the client** recommends releasing it.
5. Press **Promote to champion**: the live result rises to 46%. **Roll back** puts the first version back.

## Why it is built this way

- The score is late parcels found in the riskiest 20%, because that is all the dispatchers can act on.
- The latest week is never used for training, so the gates test each challenger on parcels it has not seen.
- A gate rejects any input recorded after dispatch. Such inputs make a model look excellent in testing and useless in use.
- Going live moves a `champion` label between registered versions. The old version stays, so undoing it is one step.

## Technical details

- Python, SQL and FastAPI. Features are a SQL view with a trailing four week late rate per region.
- MLflow tracking and model registry (runs, versions, `champion` and `challenger` aliases), the same registry calls a Databricks workspace serves. Here they run against a local SQLite file.
- scikit-learn logistic regression. Drift is the population stability index against the training weeks.
- Tests (pytest) cover drift, each recipe passing or being blocked, promotion, rollback and reset. CI runs them.
- Not included: Databricks itself, Unity Catalog, Spark, scheduled jobs, model serving endpoints, sign-in. Visitors share one registry and it resets on restart.

```sh
docker build -t model-desk . && docker run -p 8080:8080 model-desk
```
