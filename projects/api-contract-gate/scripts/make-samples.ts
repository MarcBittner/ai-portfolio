// Derives the guided samples from base.yaml so each one differs only by the change it demonstrates.
import { readFileSync, writeFileSync } from "node:fs";
import { parse, stringify } from "yaml";

const base = () => parse(readFileSync("samples/base.yaml", "utf8"));
const write = (name: string, doc: unknown) => writeFileSync(`samples/${name}.yaml`, stringify(doc, { aliasDuplicateObjects: false }));

const safe = base();
safe.components.schemas.Service.properties.createdAt = { type: "string" };
safe.paths["/v1/services"].get.parameters.push({ name: "limit", in: "query", schema: { type: "integer" } });
write("safe-addition", safe);

const rename = base();
const s = rename.components.schemas.Service;
s.properties.hostname = { type: "string" };
delete s.properties.endpoint;
const body = rename.paths["/v1/services"].post.requestBody.content["application/json"].schema;
body.required.push("tier");
s.properties.state.enum.push("idle");
write("rename-and-require", rename);

const removal = base();
delete removal.paths["/v1/services/{serviceId}/usage"];
const list = removal.paths["/v1/services"].get;
list["x-scope"] = "services:admin";
write("remove-endpoint", removal);
