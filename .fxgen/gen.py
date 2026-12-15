import os, json, textwrap
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CO = "Fixture Co"
LINE = f"Independent portfolio demo built for {CO}; not affiliated with {CO} and not their product."

def w(p, s):
    p = os.path.join(R, "projects", p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(textwrap.dedent(s).lstrip("\n"))

def compliant(slug):
    w(f"{slug}/README.md", f"""
    # {slug}
    A fixture for demo-ci.

    ## Why this fits {CO}
    Fixture only.

    ## Technical details
    Fixture only.

    {LINE}
    """)
    w(f"{slug}/Dockerfile", "FROM scratch\n")
    w(f"{slug}/oracle.conf", "PORT=8080\n")
    w(f"{slug}/verify-walk.json", json.dumps({"company": CO, "steps": []}) + "\n")
    w(f"{slug}/public/index.html", f"<html><body><p>All data is synthetic.</p><footer>{LINE}</footer></body></html>\n")

PYPROJ = """
[project]
name = "{n}"
version = "0.1.0"
[project.optional-dependencies]
dev = ["pytest", "ruff"]
[tool.setuptools.packages.find]
where = ["src"]
"""

# 1 TS + Postgres
s = "fxts-demo"; compliant(s)
w(f"{s}/ci-services", "postgres\n")
w(f"{s}/package.json", json.dumps({"name": s, "version": "1.0.0", "type": "module",
    "scripts": {"test": "node --experimental-strip-types --test test/db.test.ts"}, "dependencies": {"pg": "^8.13.0"}}, indent=2) + "\n")
w(f"{s}/test/db.test.ts", """
import { test } from "node:test";
import assert from "node:assert/strict";
import pg from "pg";

test("insert and read a row", async () => {
  const c = new pg.Client({ connectionString: process.env.DATABASE_URL });
  await c.connect();
  await c.query("create table if not exists t (id serial primary key, v text)");
  await c.query("insert into t (v) values ($1)", ["hello"]);
  const r = await c.query("select v from t where v = $1", ["hello"]);
  assert.equal(r.rows[0].v, "hello");
  await c.end();
});
""")

# no ci-services -> red
s = "fxnosvc-demo"
w(f"{s}/package.json", open(os.path.join(R, "projects/fxts-demo/package.json")).read())
w(f"{s}/test/db.test.ts", open(os.path.join(R, "projects/fxts-demo/test/db.test.ts")).read())

# 2 TS + Mongo + Playwright
s = "fxmongo-demo"; compliant(s)
w(f"{s}/ci-services", "mongo\n")
w(f"{s}/package.json", json.dumps({"name": s, "version": "1.0.0", "type": "module",
    "scripts": {"test": "playwright test"}, "devDependencies": {"@playwright/test": "^1.49.0"}, "dependencies": {"mongodb": "^6.12.0"}}, indent=2) + "\n")
w(f"{s}/e2e/mongo.spec.js", """
import { test, expect } from "@playwright/test";
import { MongoClient } from "mongodb";

test("mongo round trip and a browser page", async ({ page }) => {
  const c = await MongoClient.connect(process.env.MONGO_URL);
  const col = c.db("app").collection("t");
  await col.insertOne({ v: "hello" });
  const doc = await col.findOne({ v: "hello" });
  await c.close();
  await page.setContent(`<h1>${doc.v}</h1>`);
  await expect(page.locator("h1")).toHaveText("hello");
});
""")
w(f"{s}/playwright.config.js", "export default { testDir: 'e2e' };\n")

# 3 Rails + Postgres + Redis (Rakefile written by hand-copy in commit)
def rails(s, body):
    w(f"{s}/Gemfile", """
    source "https://rubygems.org"
    gem "rails", "~> 8.0"
    gem "pg"
    gem "redis"
    gem "tzinfo-data"
    """)
    w(f"{s}/bin/rails", """
    #!/usr/bin/env ruby
    APP_PATH = File.expand_path("../config/application", __dir__)
    require_relative "../config/boot"
    require "rails/commands"
    """)
    os.chmod(os.path.join(R, "projects", s, "bin/rails"), 0o755)
    w(f"{s}/config/boot.rb", """
    ENV["BUNDLE_GEMFILE"] ||= File.expand_path("../Gemfile", __dir__)
    require "bundler/setup"
    """)
    w(f"{s}/config/application.rb", """
    require_relative "boot"
    require "rails"
    require "active_record/railtie"
    Bundler.require(*Rails.groups)
    module Fx
      class Application < Rails::Application
        config.load_defaults 8.0
        config.eager_load = false
        config.secret_key_base = "fixture"
        config.active_support.to_time_preserves_timezone = :zone
      end
    end
    """)
    w(f"{s}/config/environment.rb", 'require_relative "application"\nRails.application.initialize!\n')
    w(f"{s}/config/environments/test.rb", "Rails.application.configure do\n  config.eager_load = false\n  config.cache_classes = true\nend\n")
    w(f"{s}/config/database.yml", "default: &d\n  adapter: postgresql\n  url: <%= ENV['DATABASE_URL'] %>\ntest:\n  <<: *d\ndevelopment:\n  <<: *d\n")
    w(f"{s}/config/routes.rb", "Rails.application.routes.draw do\nend\n")
    w(f"{s}/test/test_helper.rb", 'ENV["RAILS_ENV"] ||= "test"\nrequire_relative "../config/environment"\nrequire "rails/test_help"\n')
    w(f"{s}/test/smoke_test.rb", body)

s = "fxrails-demo"; compliant(s)
w(f"{s}/ci-services", "postgres\nredis\n")
rails(s, """
require "test_helper"
class SmokeTest < ActiveSupport::TestCase
  test "postgres and redis" do
    assert_equal 1, ActiveRecord::Base.connection.select_value("select 1").to_i
    assert_equal "PONG", Redis.new(url: ENV.fetch("REDIS_URL")).ping
  end
end
""")
s = "fxbadrb-demo"
rails(s, """
require "test_helper"
class SmokeTest < ActiveSupport::TestCase
  test "planted failure" do
    assert false
  end
end
""")

# 4 mixed python + go + web
s = "fxmixed-demo"; compliant(s)
w(f"{s}/pyproject.toml", PYPROJ.format(n="fxmixed"))
w(f"{s}/src/fxmixed/__init__.py", "X = 1\n")
w(f"{s}/tests/test_x.py", "from fxmixed import X\n\n\ndef test_x():\n    assert X == 1\n")
w(f"{s}/adapters/go.mod", "module fxmixed/adapters\n\ngo 1.21\n")
w(f"{s}/adapters/a.go", "package adapters\n\nfunc Add(a, b int) int { return a + b }\n")
w(f"{s}/adapters/a_test.go", 'package adapters\n\nimport "testing"\n\nfunc TestAdd(t *testing.T) {\n\tif Add(1, 2) != 3 {\n\t\tt.Fatal("bad")\n\t}\n}\n')
w(f"{s}/web/package.json", json.dumps({"name": "web", "version": "1.0.0", "scripts": {"test": "node --test"}}, indent=2) + "\n")
w(f"{s}/web/test/a.test.js", 'import { test } from "node:test";\nimport assert from "node:assert/strict";\ntest("a", () => assert.equal(1 + 1, 2));\n')

# 5 python + static SPA
s = "fxspa-demo"; compliant(s)
w(f"{s}/pyproject.toml", PYPROJ.format(n="fxspa"))
w(f"{s}/src/fxspa/__init__.py", "")
w(f"{s}/src/fxspa/static/index.html", f"<html><body><p>synthetic data</p><footer>{LINE}</footer></body></html>\n")
w(f"{s}/tests/test_static.py", 'import pathlib\n\n\ndef test_static():\n    p = pathlib.Path(__file__).parent.parent / "src/fxspa/static/index.html"\n    assert "synthetic" in p.read_text()\n')

# planted failures per toolchain
s = "fxbadpy-demo"
w(f"{s}/pyproject.toml", PYPROJ.format(n="fxbadpy"))
w(f"{s}/src/fxbadpy/__init__.py", "")
w(f"{s}/tests/test_x.py", "def test_x():\n    assert False\n")
s = "fxbadgo-demo"
w(f"{s}/go.mod", "module fxbadgo\n\ngo 1.21\n")
w(f"{s}/a_test.go", 'package fxbadgo\n\nimport "testing"\n\nfunc TestX(t *testing.T) {\n\tt.Fatal("planted")\n}\n')
s = "fxbadnode-demo"
w(f"{s}/package.json", json.dumps({"name": s, "version": "1.0.0", "type": "module", "scripts": {"test": "node --test"}}, indent=2) + "\n")
w(f"{s}/test/a.test.js", 'import { test } from "node:test";\nimport assert from "node:assert/strict";\ntest("planted", () => assert.equal(1, 2));\n')

# lint mutation script
open(os.path.join(R, ".github/workflows/ci-fixtures-lint.yml"), "w").write("""name: ci-fixtures-lint
on:
  push:
    branches: ["demo/ci-fixtures"]
jobs:
  mutate:
    runs-on: [self-hosted, paradox]
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
      - run: bash .fxgen/mutate.sh
""")
