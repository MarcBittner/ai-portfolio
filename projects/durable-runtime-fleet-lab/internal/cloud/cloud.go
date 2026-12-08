// Package cloud is a simulated customer-cloud API with optional idempotency keys.
package cloud

import (
	"errors"
	"fmt"
	"sync"
)

var ErrAlreadyExists = errors.New("AlreadyExists")

type Op struct {
	Name     string
	Resource bool
	Unique   bool    // second create for the same tenant fails with AlreadyExists
	Monthly  float64 // USD per month while the resource exists
}

type Resource struct {
	ID       string  `json:"id"`
	Op       string  `json:"op"`
	Tenant   string  `json:"tenant"`
	Workflow string  `json:"workflow"`
	Monthly  float64 `json:"monthly"`
}

type Cloud struct {
	mu      sync.Mutex
	seq     int
	byKey   map[string]string
	unique  map[string]bool
	res     []Resource
	Calls   int
	Deduped int
}

func New() *Cloud {
	return &Cloud{byKey: map[string]string{}, unique: map[string]bool{}}
}

// Do performs op for tenant. A non-empty key makes the call idempotent: a repeat returns the
// first result without creating anything.
func (c *Cloud) Do(op Op, tenant, workflow, key string) (id string, replayed bool, err error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.Calls++
	if key != "" {
		if prev, ok := c.byKey[key]; ok {
			c.Deduped++
			return prev, true, nil
		}
	}
	if op.Unique && c.unique[op.Name+"/"+tenant] {
		return "", false, fmt.Errorf("%s %s: %w", op.Name, tenant, ErrAlreadyExists)
	}
	c.seq++
	id = fmt.Sprintf("%s-%03d", op.Name, c.seq)
	if op.Unique {
		c.unique[op.Name+"/"+tenant] = true
	}
	if op.Resource {
		c.res = append(c.res, Resource{id, op.Name, tenant, workflow, op.Monthly})
	}
	if key != "" {
		c.byKey[key] = id
	}
	return id, false, nil
}

func (c *Cloud) Resources() []Resource {
	c.mu.Lock()
	defer c.mu.Unlock()
	return append([]Resource(nil), c.res...)
}

func (c *Cloud) Counters() (calls, deduped int) {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.Calls, c.Deduped
}
