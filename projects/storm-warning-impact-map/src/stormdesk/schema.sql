CREATE EXTENSION IF NOT EXISTS postgis;
DROP TABLE IF EXISTS counties, sites, rivers, gauges, readings, rejected, cell, warnings, clock;

CREATE TABLE clock (step int NOT NULL);
CREATE TABLE counties (name text PRIMARY KEY, population int NOT NULL, geom geometry(Polygon, 4326) NOT NULL);
CREATE TABLE sites (id serial PRIMARY KEY, name text NOT NULL, kind text NOT NULL, geom geometry(Point, 4326) NOT NULL);
CREATE TABLE rivers (name text PRIMARY KEY, geom geometry(LineString, 4326) NOT NULL);
CREATE TABLE gauges (
  id text PRIMARY KEY, name text NOT NULL, river_order int NOT NULL,
  action_ft real NOT NULL, flood_ft real NOT NULL, geom geometry(Point, 4326) NOT NULL);
CREATE TABLE readings (
  gauge_id text NOT NULL REFERENCES gauges, step int NOT NULL, stage_ft real NOT NULL, rain_in real NOT NULL,
  PRIMARY KEY (gauge_id, step));
CREATE TABLE rejected (id serial PRIMARY KEY, step int NOT NULL, source text NOT NULL, reason text NOT NULL);
CREATE TABLE cell (step int PRIMARY KEY, gust_mph int NOT NULL, heading_deg int NOT NULL, speed_mph int NOT NULL,
  geom geometry(Point, 4326) NOT NULL);
CREATE TABLE warnings (
  id serial PRIMARY KEY, hazard text NOT NULL, issued_step int NOT NULL, expires_step int NOT NULL,
  cancelled boolean NOT NULL DEFAULT false, geom geometry(Polygon, 4326) NOT NULL);
CREATE INDEX ON sites USING gist (geom);
CREATE INDEX ON counties USING gist (geom);
CREATE INDEX ON warnings USING gist (geom);
