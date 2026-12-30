"""Discovery answers to a deployment plan, and a trial result to a written readout. Templates, no model."""

EDGES = {
    "cloudfront": ("Amazon CloudFront", "A Lambda@Edge function on the viewer request, before the cache.", """\
export const handler = async (event) => {
  const req = event.Records[0].cf.request;
  try {
    const res = await fetch("https://decide.example/check", {
      method: "POST", signal: AbortSignal.timeout(150),
      body: JSON.stringify({ ip: req.clientIp, path: req.uri,
        agent: req.headers["user-agent"]?.[0].value }),
    });
    if (res.status === 403) return { status: "403" };
  } catch {
    // Fail open: a slow decision service must not take the shop down.
  }
  return req;
};"""),
    "nginx": ("Nginx reverse proxy", "An auth_request subrequest before the request is passed on.", """\
location / {
    auth_request /_check;
    proxy_pass http://shop;
}
location = /_check {
    internal;
    proxy_pass https://decide.example/check;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Client-IP $remote_addr;
    proxy_set_header X-Path $request_uri;
    proxy_connect_timeout 150ms;
    proxy_read_timeout 150ms;
    # Fail open: a slow or broken decision service answers "allowed".
    proxy_intercept_errors on;
    error_page 500 502 503 504 = @open;
}
location @open { return 204; }"""),
    "varnish": ("Varnish cache", "A first pass to the decision service in vcl_recv, then a restart to the shop.", """\
sub vcl_recv {
    if (req.restarts == 0) {
        set req.http.X-Method = req.method;
        set req.backend_hint = decide;
        return (pass);
    }
}
sub vcl_deliver {
    if (req.restarts == 0 && resp.status != 403) {
        set req.method = req.http.X-Method;
        return (restart);   # anything but 403 goes on: fail open
    }
}"""),
    "none": ("No proxy or CDN in front", "Middleware in the application, ahead of every route.", """\
@app.middleware("http")
async def check(request, call_next):
    try:
        res = await client.post("https://decide.example/check", timeout=0.15,
                                json={"ip": request.client.host, "path": request.url.path})
        if res.status_code == 403:
            return Response(status_code=403)
    except httpx.HTTPError:
        pass  # fail open
    return await call_next(request)"""),
}


def plan(edge: str, web: bool, app: bool, api: bool) -> dict:
    name, where, snippet = EDGES[edge]
    steps, gaps = [f"{where} Start in monitor mode: record the verdict, stop nothing."], []
    if web:
        steps.append("Website: add the page script, so a browser can be told apart from a script that only fetches pages.")
    if app:
        steps.append("Mobile app: ship the app SDK. The page script never runs there, so a script rule would stop "
                     "every app user.")
        gaps.append("The SDK needs an app release; old versions keep calling without it.")
    if api:
        steps.append("Partner API: no browser to check. Identify callers by API key and limit each key.")
        gaps.append("A leaked partner key passes; it needs its own rate limit and rotation.")
    if edge == "none":
        gaps.append("Refused requests still reach the application servers and use their capacity.")
    if edge in ("cloudfront", "varnish"):
        gaps.append("Requests that reach the origin directly skip the check; restrict the origin to the edge.")
    return {"edge": name, "steps": steps, "gaps": gaps, "snippet": snippet}


def readout(audience: str, monitor: bool, result: dict, deployment: dict) -> str:
    met = sum(c["met"] for c in result["criteria"])
    verb = "would have been stopped" if monitor else "were stopped"
    bad = [g for g in result["groups"] if g["class"] != "bot" and g["stopped"]]
    missed = [g for g in result["groups"] if g["class"] == "bot" and g["stopped"] < g["total"]]
    lines = [f"Trial readout: {met} of {len(result['criteria'])} success criteria met."]
    if monitor:
        lines.append("Monitor mode: nothing was stopped. The figures show what blocking would do.")
    if audience == "executive":
        lines.append(f"Of every 100 bot requests, about {round(result['bot_pct'])} {verb}.")
        people = sum(g["stopped"] for g in bad if g["class"] == "person")
        lines.append(f"Requests from real customers that {verb}: {people}."
                     + (" That is lost sales and support calls." if people else ""))
        lines.append("Recommendation: " + ("move to blocking on sign-in and checkout first."
                     if met == len(result["criteria"]) else "keep monitoring and fix the items below first."))
    else:
        lines.append(f"Replayed {result['requests']} requests. Bot requests: {result['bot_pct']}% {verb}. "
                     f"People's requests: {result['people_pct']}%. Challenges passed: {result['challenged']}.")
        lines.append(f"Placement: {deployment['edge']}.")
        lines += [f"- {c['text']}: {c['got']} ({'met' if c['met'] else 'NOT met'})" for c in result["criteria"]]
    for g in bad:
        lines.append(f"Fix: {g['label']}: {g['stopped']} of {g['total']} {verb} "
                     f"({g['why'][0]['rule'].lower()}).")
    for g in missed:
        lines.append(f"Still open: {g['label']}: {g['total'] - g['stopped']} of {g['total']} get through.")
    lines += [f"Known gap: {gap}" for gap in deployment["gaps"]]
    return "\n".join(lines)
