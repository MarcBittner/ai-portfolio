package plan

import (
	"strings"
	"testing"
)

func TestReadPlan(t *testing.T) {
	d, err := Read(strings.NewReader(`{"format_version":"1.2","resource_changes":[
	{"address":"module.c.aws_elasticache_parameter_group.p","type":"aws_elasticache_parameter_group","mode":"managed","change":{"actions":["update"],
	 "before":{"name":"p","parameter":[{"name":"maxmemory-policy","value":"volatile-lru"}]},"after":{"name":"p","parameter":[{"name":"maxmemory-policy","value":"allkeys-lru"}]}}},
	{"address":"module.c.aws_elasticache_replication_group.g","type":"aws_elasticache_replication_group","mode":"managed","change":{"actions":["delete","create"],
	 "before":{"num_node_groups":3,"replicas_per_node_group":1,"parameter_group_name":"p","node_type":"cache.r7g.large"},
	 "after":{"num_node_groups":4,"replicas_per_node_group":1,"parameter_group_name":"p","node_type":"cache.r7g.large"},"replace_paths":[["at_rest_encryption_enabled"]]}}]}`))
	if err != nil {
		t.Fatal(err)
	}
	g := d.Groups[0]
	if d.Kind != "plan" || *g.Shards != 4 || g.ReplacePaths[0] != "at_rest_encryption_enabled" || g.Params["maxmemory-policy"] != "allkeys-lru" ||
		len(g.ParamChanges) != 1 || g.Changed[0] != (Change{"num_node_groups", "3", "4"}) {
		t.Fatalf("%+v", g)
	}
}

func TestReadStateInChildModule(t *testing.T) {
	d, err := Read(strings.NewReader(`{"format_version":"1.0","values":{"root_module":{"child_modules":[{"resources":[
	{"address":"g","type":"aws_elasticache_replication_group","values":{"num_cache_clusters":3}}]}]}}}`))
	if err != nil || d.Kind != "state" || *d.Groups[0].Shards != 1 || *d.Groups[0].Replicas != 2 {
		t.Fatalf("%+v %v", d, err)
	}
}

func TestReadRejects(t *testing.T) {
	for _, in := range []string{`{}`, `x`, `{"format_version":"1.2","resource_changes":[]}`} {
		if _, err := Read(strings.NewReader(in)); err == nil {
			t.Errorf("accepted %q", in)
		}
	}
}
