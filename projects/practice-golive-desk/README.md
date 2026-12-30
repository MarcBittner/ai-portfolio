# Practice go-live desk

Live: https://practice-golive-desk.demo.tanglement.ai

Can each cardiology practice that is joining go live on its date?

- Six data quality checks on the practice's feeds, each a real SQL query (SQLite stands in for a warehouse), with a fix for each
- Security and compliance gates with owners; open ones set the earliest possible date
- Only clean charges load; CSV download for a BI tool
- A status note written from the same numbers

Python, FastAPI, SQL, React (vendored, MIT licence, no build step). All data is made up. Nothing is stored.

    ./run.sh setup && ./run.sh test && ./run.sh serve
