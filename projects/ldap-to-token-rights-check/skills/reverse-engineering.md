# Reverse engineering

## Input
The source folder of one Java application: `.java` files, route and job XML, properties, schema and the handed-over list of parts.

## Steps
1. Parse every Java file and resolve each method call to the method it reaches.
2. Read routes and jobs from the XML. Each is an entry point.
3. Read the SQL strings each method runs and take table names from a SQL parser, not from a text search.
4. Follow the calls from each entry point and collect its tables and permission checks.
5. Compare the packages with the handed-over list and mark what is missing from it.

## Known failure modes
- SQL put together while the program runs: the table is unknown. List it for a person.
- A class picked by name while the program runs: the target is unknown. List it for a person.
- A call the type solver cannot resolve (records and generated code can do this). List it, never guess.
- A job started by a scheduler outside the repository leaves no trace here. Ask the operations team.

## Check that proves the output
`MapTest.theMapFollowsTheSource`, `MapTest.listsWhatItCannotReadInsteadOfGuessing`
