return {
  name = "prompt-guard",
  fields = {
    { config = { type = "record", fields = {
      { max_chars = { type = "integer", default = 600, gt = 0 } },
    } } },
  },
}
