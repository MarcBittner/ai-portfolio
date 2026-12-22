import { readFileSync } from "node:fs";
// @ts-expect-error fengari ships no types
import fengari from "fengari";

const { lua, lauxlib, lualib, to_luastring, to_jsstring } = fengari;

export function runLua(source: string): string {
  const L = lauxlib.luaL_newstate();
  lualib.luaL_openlibs(L);
  if (lauxlib.luaL_dostring(L, to_luastring(source)) !== lua.LUA_OK) throw new Error(to_jsstring(lua.lua_tostring(L, -1)));
  return to_jsstring(lauxlib.luaL_tolstring(L, -1));
}

export function plugin(name: string): string {
  return readFileSync(new URL(`../gateway/kong/plugins/${name}/handler.lua`, import.meta.url), "utf8");
}
