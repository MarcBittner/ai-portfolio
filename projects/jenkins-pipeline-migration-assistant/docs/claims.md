# Claims

- "**Code converts, compares and finds the security problems.**" | src/jenkins_migration/appsec.py:30 | ran locally with the model box unticked
- "**The YAML is read back and compared with what the parser read.**" | src/jenkins_migration/diff.py:100 | ran a file with concurrency options, deleteDir and a stage label: none of them appeared in the diff
- "**The model's pick is checked against the open items.**" | src/jenkins_migration/narrate.py:30 | read first_item; tests pass
- "The page lists 19 changed behaviours, none lost, and two added security scan steps." | src/jenkins_migration/samples.py:1 | converted the Java sample locally: 0 lost, 19 changed, 2 added
- "Six items need a person, and three high severity findings appear." | src/jenkins_migration/samples.py:1 | converted the legacy sample locally
- "120 generated pipeline files are sorted into three migration waves." | src/jenkins_migration/fleet.py:8 | opened Fleet plan locally

## Not run
- No live demo exists, so the steps were walked on a local server.
- The model path was not run.
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
