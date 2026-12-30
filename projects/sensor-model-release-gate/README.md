# Sensor model release gate

A leak-test model is trained in Python (scikit-learn) and served by C# (ASP.NET Core, .NET 8, SQLite).
Before it goes to the sites, five checks run on a held-out set:

- C# and Python give the same score for every part
- no site misses more leaking parts than today's rule
- good parts rejected stay under the limit at every site
- every column the model reads exists in each site's database version
- a second training run gives the same numbers

A model that fails a check cannot be released. All parts, sites and readings are made up.

## Run

    docker build -t release-gate . && docker run --rm -p 8080:8080 release-gate

## Test

    pip install -r ml/requirements.txt
    python ml/train.py --out artifacts
    dotnet test tests/Gate.Tests
