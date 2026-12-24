import { useEffect, useState } from "react";
import { get } from "./api";

/** Load when the path or the version changes. An answer that comes too late is dropped. */
export function useLoad<T>(path: string, version: number): [T | undefined, string] {
  const [state, setState] = useState<{ path: string; data?: T; error: string }>({ path, error: "" });
  useEffect(() => {
    let current = true;
    get<T>(path).then(
      (data) => current && setState({ path, data, error: "" }),
      (e: Error) => current && setState({ path, error: e.message }));
    return () => { current = false; };
  }, [path, version]);
  return state.path === path ? [state.data, state.error] : [undefined, ""];
}
