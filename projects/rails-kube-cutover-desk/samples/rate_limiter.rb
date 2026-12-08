class RateLimiter
  @@hits = Hash.new(0)

  def initialize(app, limit: 100)
    @app = app
    @limit = limit
  end

  def call(env)
    key = env["REMOTE_ADDR"]
    @@hits[key] += 1
    return [429, {}, ["slow down"]] if @@hits[key] > @limit

    @app.call(env)
  end
end
