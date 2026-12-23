function onOpen() {
  SpreadsheetApp.getUi().createMenu('Move desk')
    .addItem('Start or resume the move', 'startMove')
    .addItem('Verify', 'verifyFromSheet')
    .addToUi();
}

/* The job (inventory and decisions) is a JSON file in Drive whose id is in script properties. */
function loadJob_() {
  var id = PropertiesService.getScriptProperties().getProperty('JOB_FILE');
  return JSON.parse(DriveApp.getFileById(id).getBlob().getDataAsString());
}

function startMove() {
  stopTriggers_();
  ScriptApp.newTrigger('runScheduledBatch').timeBased().everyMinutes(10).create();
  runScheduledBatch();
}

function runScheduledBatch() {
  var job = loadJob_();
  var result = runBatch(job, job.decisions);
  console.log(result.log.join('\n'));
  if (!result.left) stopTriggers_();
}

function verifyFromSheet() {
  var job = loadJob_();
  console.log(JSON.stringify(verifyMove(job, job.decisions, {})));
}

function stopTriggers_() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'runScheduledBatch') ScriptApp.deleteTrigger(t);
  });
}
