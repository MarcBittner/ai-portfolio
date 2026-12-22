return {
  name = "route-stats",
  fields = {
    { config = { type = "record", fields = {
      { action = { type = "string", default = "record", one_of = { "record", "read", "reset" } } },
    } } },
  },
}
