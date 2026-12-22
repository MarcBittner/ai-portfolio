const STATUS_12 = ["passed", "completed", "failed", "incomplete", "browsed", "not attempted"];

// A small run-time environment: enough of SCORM 1.2 and 2004 to catch a module that reports wrongly.
export function createLms(v2004, onChange = () => {}) {
  const data = v2004
    ? { "cmi.completion_status": "unknown", "cmi.location": "" }
    : { "cmi.core.lesson_status": "not attempted", "cmi.core.lesson_location": "" };
  const log = [];
  let state = "new";
  let error = "0";

  const answer = (name, args, code, value) => {
    error = code;
    log.push(`${name}(${args.map((a) => JSON.stringify(a)).join(", ")}) → ${JSON.stringify(value)}${code === "0" ? "" : ` error ${code}`}`);
    onChange(lms);
    return value;
  };
  const running = () => state === "running";
  const codes = v2004 ? { get: "122", set: "132", value: "406", again: "103" } : { get: "301", set: "301", value: "405", again: "101" };

  const operations = {
    Initialize: () => {
      if (state !== "new") return [codes.again, "false"];
      state = "running";
      return ["0", "true"];
    },
    GetValue: (key) => (running() ? ["0", data[key] ?? ""] : [codes.get, ""]),
    SetValue: (key, value) => {
      if (!running()) return [codes.set, "false"];
      if (key === "cmi.core.lesson_status" && !STATUS_12.includes(value)) return [codes.value, "false"];
      if (/score\.raw$/.test(key) && !(Number(value) >= 0 && Number(value) <= 100)) return [codes.value, "false"];
      data[key] = value;
      return ["0", "true"];
    },
    Commit: () => (running() ? ["0", "true"] : [v2004 ? "142" : "301", "false"]),
    Terminate: () => {
      if (!running()) return [v2004 ? "112" : "301", "false"];
      state = "done";
      return ["0", "true"];
    },
  };

  const names = v2004
    ? { Initialize: "Initialize", GetValue: "GetValue", SetValue: "SetValue", Commit: "Commit", Terminate: "Terminate" }
    : { Initialize: "LMSInitialize", GetValue: "LMSGetValue", SetValue: "LMSSetValue", Commit: "LMSCommit", Terminate: "LMSFinish" };
  const api = Object.fromEntries(Object.entries(names).map(([op, name]) => [name, (...args) => {
    const [code, value] = operations[op](...args);
    return answer(name, args, code, value);
  }]));
  api[v2004 ? "GetLastError" : "LMSGetLastError"] = () => error;
  api[v2004 ? "GetErrorString" : "LMSGetErrorString"] = (code) => (code === "0" ? "No error" : `SCORM error ${code}`);
  api[v2004 ? "GetDiagnostic" : "LMSGetDiagnostic"] = (code) => code || error;

  const lms = { api, data, log };
  return lms;
}
