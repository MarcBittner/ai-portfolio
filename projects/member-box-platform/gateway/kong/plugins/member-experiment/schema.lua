return {
  name = "member-experiment",
  fields = {
    { config = { type = "record", fields = {
      { experiment = { type = "string", required = true } },
      { percent_b = { type = "integer", default = 50, between = { 0, 100 } } },
    } } },
  },
}
