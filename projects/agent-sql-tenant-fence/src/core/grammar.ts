/**
 * The part of PostgreSQL's grammar an agent may use, field by field. A node or field that is not
 * listed is refused, so a new language feature stays closed until somebody adds it here.
 *
 * "*" holds nodes, "=" holds a plain value, any other string names the type of an unwrapped struct.
 */
export const GRAMMAR: Record<string, Record<string, string>> = {
  SelectStmt: {
    targetList: "*", fromClause: "*", whereClause: "*", groupClause: "*", groupDistinct: "=", havingClause: "*",
    distinctClause: "*", windowClause: "*", sortClause: "*", limitCount: "*", limitOffset: "*", limitOption: "=",
    valuesLists: "*", op: "=", all: "=", larg: "SelectStmt", rarg: "SelectStmt", withClause: "WithClause",
  },
  WithClause: { ctes: "*" },
  CommonTableExpr: { ctename: "=", ctematerialized: "=", ctequery: "*" },
  RangeVar: { schemaname: "=", relname: "=", inh: "=", relpersistence: "=", alias: "Alias" },
  RangeSubselect: { lateral: "=", subquery: "*", alias: "Alias" },
  JoinExpr: { jointype: "=", larg: "*", rarg: "*", usingClause: "*", quals: "*", alias: "Alias" },
  Alias: { aliasname: "=" },
  ResTarget: { name: "=", val: "*" },
  ColumnRef: { fields: "*" },
  A_Star: {},
  String: { sval: "=" },
  A_Const: { ival: "=", fval: "=", sval: "=", boolval: "=", isnull: "=" },
  A_Expr: { kind: "=", name: "*", lexpr: "*", rexpr: "*" },
  BoolExpr: { boolop: "=", args: "*" },
  NullTest: { arg: "*", nulltesttype: "=" },
  BooleanTest: { arg: "*", booltesttype: "=" },
  SubLink: { subLinkType: "=", testexpr: "*", operName: "*", subselect: "*" },
  FuncCall: {
    funcname: "*", args: "*", agg_order: "*", agg_filter: "*", over: "WindowDef", agg_within_group: "=",
    agg_star: "=", agg_distinct: "=", funcformat: "=",
  },
  WindowDef: { name: "=", refname: "=", partitionClause: "*", orderClause: "*", frameOptions: "=", startOffset: "*", endOffset: "*" },
  SortBy: { node: "*", sortby_dir: "=", sortby_nulls: "=" },
  GroupingSet: { kind: "=", content: "*" },
  CaseExpr: { arg: "*", args: "*", defresult: "*" },
  CaseWhen: { expr: "*", result: "*" },
  CoalesceExpr: { args: "*" },
  MinMaxExpr: { op: "=", args: "*" },
  TypeCast: { arg: "*", typeName: "TypeName" },
  TypeName: { names: "*", typemod: "=", typmods: "*", arrayBounds: "*" },
  Integer: { ival: "=" },
  A_ArrayExpr: { elements: "*" },
  List: { items: "*" },
  RowExpr: { args: "*", row_format: "=" },
  SQLValueFunction: { op: "=", typmod: "=" },
};

export const POSITIONS = new Set(["location", "stmt_location", "stmt_len", "list_start", "list_end", "rexpr_list_start", "rexpr_list_end", "name_location"]);

const words = (s: string) => new Set(s.trim().split(/\s+/));

export const FUNCTIONS = words(`
  count sum avg min max stddev variance percentile_cont percentile_disc mode bool_and bool_or
  row_number rank dense_rank ntile lag lead first_value last_value
  abs round ceil ceiling floor trunc sign mod
  lower upper length left right substring substr split_part btrim ltrim rtrim position concat
  now date_trunc date_part extract to_char age make_interval make_date timezone overlaps`);
export const TYPES = words("int2 int4 int8 numeric float4 float8 text varchar bool date time timestamp timestamptz interval");
export const OPERATORS = words("= <> < <= > >= + - * / % || ~~ !~~ ~~* !~~* BETWEEN SYMMETRIC");
export const CLOCK = words("SVFOP_CURRENT_DATE SVFOP_CURRENT_TIMESTAMP SVFOP_LOCALTIMESTAMP");

/** Functions that hand a token back unchanged, or only count it. */
export const TOKEN_SAFE = words("count min max first_value last_value lag lead");
/** Which rows these pick depends on ties, so two correct runs can differ. */
export const TIE_DEPENDENT = words("row_number ntile lag lead first_value last_value mode");

export const WHY: Record<string, string> = {
  "SelectStmt.lockingClause": "Row locks (FOR UPDATE) could hold up real payments.",
  "SelectStmt.intoClause": "SELECT INTO would create a table.",
  RangeFunction: "Functions in FROM can build rows without a table, and without limits.",
  RangeTableSample: "Sampling reads the table under the fence.",
  ParamRef: "Numbered parameters belong to the fence.",
  SQLValueFunction: "The query may ask for the date, not for who is connected.",
  "FuncCall.func_variadic": "VARIADIC calls are not on the list.",
  "JoinExpr.isNatural": "A natural join changes when a column is hidden. Name the columns with ON or USING.",
  InsertStmt: "Agents only read.",
  UpdateStmt: "Agents only read.",
  DeleteStmt: "Agents only read.",
  MergeStmt: "Agents only read.",
};
