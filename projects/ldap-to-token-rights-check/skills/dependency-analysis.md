# Dependency analysis

## Input
The map from reverse engineering and the upgrade that is planned.

## Steps
1. Find the lines that use the library being replaced.
2. Find every call into the files that hold those lines.
3. Add the configuration lines and directory entries the library reads.
4. Cut the work into one piece per part. Put what others depend on first.
5. Rate risk: High if the piece books money, guards every request, or was not on the handed-over list.

## Known failure modes
- A job that nobody listed still signs in. Start from the code, not from the list.
- A setting that names a group is a dependency even though no code imports it.

## Check that proves the output
`MapTest.marksTheNightlyJobAsNotOnTheHandedOverListAndReachedByTheChange`, `MapTest.piecesPutTheGroupMappingAndSignInClassFirst`
