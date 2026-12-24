export function notFound(): Response {
  return Response.json({ error: "Not found" }, { status: 404 });
}

export function signIn(): Response {
  return Response.json({ error: "Please sign in" }, { status: 401 });
}
