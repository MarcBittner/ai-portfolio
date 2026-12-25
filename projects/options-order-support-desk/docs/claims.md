# Claims checked

- "Each fix is a second class behind a C# interface." | src/OrderSupport.Api/Components.cs:11 | read Components.cs and Engine.cs:28; IMarketData, IRiskGate, IFillBook each have the two classes
- "The morning is a fixed list, so a fix is checked on the case that failed." | src/OrderSupport.Api/SampleSession.cs:8 | GET /api/session twice on a local run, identical md5
- "A fix button changes the pipeline, not the alert list." | src/OrderSupport.Api/Engine.cs:26 | GET /api/session with each single fix: its alert went, the other two stayed
- "The server holds no list of your fixes." | src/OrderSupport.Api/Program.cs:19 | GET without fixes after GET with fixes returned all three alerts; reload read in wwwroot/index.html
- "A price more than 20% from the model value is stopped, with a floor of $0.10." | src/OrderSupport.Api/Components.cs:53 | POST price 4.16 sent, 4.18 stopped (theo 3.47)
- "The API refuses a quantity outside 1 to 10,000, a price that is not above zero and below 10,000, and a series it does not know." | src/OrderSupport.Api/Program.cs:20 | POST qty 10001, price 10000, series x, each refused

## Not run

None of the Try it steps. They were run on the live address. No Docker image was built.

## Pictures

pending

## Unsure

none
