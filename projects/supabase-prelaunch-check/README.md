# Pre-launch check for a Supabase and Vercel product

Paste a prototype's migration SQL, environment variable names and `vercel.json`. The page answers
"do not ship", "not ready" or "ready to ship", explains each problem in plain words with the repair,
and writes a short note for the team. Everything runs in the browser. The sample is made up.

It reads text for common mistakes: tables without row level security, rules that allow everything,
rules that trust `user_metadata`, security definer functions, views that skip the rules, public
file buckets, secrets in browser-visible variables, missing headers and open CORS. It does not
connect to a database or test a running product, and it is not a full SQL parser.

    npm ci && npm test && npm run build && npm start   # http://localhost:8080
