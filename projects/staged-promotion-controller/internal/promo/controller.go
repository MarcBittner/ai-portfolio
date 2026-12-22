package promo

import (
	"context"
	"fmt"
	"log"
	"strconv"
	"strings"
	"sync"
	"time"

	"k8s.io/client-go/util/workqueue"
)

// Controller reconciles clusters and promotions from a rate-limited work queue, the way a Kubernetes operator does.
// mu makes a reconcile and an API write take turns, so neither acts on state the other is changing.
type Controller struct {
	Store   *Store
	Rollout time.Duration
	Resync  time.Duration
	mu      sync.Mutex
	queue   workqueue.RateLimitingInterface
}

func NewController(s *Store) *Controller {
	return &Controller{
		Store:   s,
		Rollout: 1500 * time.Millisecond,
		Resync:  time.Second,
		queue:   workqueue.NewRateLimitingQueue(workqueue.NewItemExponentialFailureRateLimiter(500*time.Millisecond, 30*time.Second)),
	}
}

func (c *Controller) Run(ctx context.Context, workers int) {
	for i := 0; i < workers; i++ {
		go func() {
			for c.next(ctx) {
			}
		}()
	}
	t := time.NewTicker(c.Resync)
	defer t.Stop()
	for {
		c.enqueueAll(ctx)
		select {
		case <-ctx.Done():
			c.queue.ShutDown()
			return
		case <-t.C:
		}
	}
}

func (c *Controller) enqueueAll(ctx context.Context) {
	fleet, err := c.Store.Fleet(ctx)
	if err != nil {
		log.Print(err)
		return
	}
	for _, cl := range fleet {
		c.queue.Add("cluster/" + cl.Name)
	}
	promos, err := c.Store.Promotions(ctx)
	if err != nil {
		log.Print(err)
		return
	}
	for _, p := range promos {
		if p.Open() {
			c.queue.Add("promotion/" + strconv.FormatInt(p.ID, 10))
		}
	}
}

func (c *Controller) next(ctx context.Context) bool {
	key, stop := c.queue.Get()
	if stop {
		return false
	}
	defer c.queue.Done(key)
	if err := c.Reconcile(ctx, key.(string)); err != nil && ctx.Err() == nil {
		log.Printf("reconcile %s: %v", key, err)
		c.queue.AddRateLimited(key)
		return true
	}
	c.queue.Forget(key)
	return true
}

func (c *Controller) Reconcile(ctx context.Context, key string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	kind, name, _ := strings.Cut(key, "/")
	if kind == "cluster" {
		return c.cluster(ctx, name)
	}
	id, err := strconv.ParseInt(name, 10, 64)
	if err != nil {
		return err
	}
	return c.promotion(ctx, id)
}

func (c *Controller) cluster(ctx context.Context, name string) error {
	cl, age, err := c.Store.Cluster(ctx, name)
	if err != nil {
		return err
	}
	switch {
	case cl.Phase == PhaseProgressing:
		if age < c.Rollout {
			return nil
		}
		ok, msg := HealthCheck(cl.Desired, cl.Region)
		cl.Live, cl.Message = cl.Desired, msg
		cl.Phase = PhaseHealthy
		action := "cluster.healthy"
		if !ok {
			cl.Phase, action = PhaseDegraded, "cluster.degraded"
		}
		if err := c.Store.SaveCluster(ctx, cl); err != nil {
			return err
		}
		return c.Store.Record(ctx, "controller", action, cl.Desired, strings.TrimSpace(cl.Name+" "+msg))
	case cl.Live != cl.Desired:
		if cl.Phase == PhaseHealthy {
			if err := c.Store.Record(ctx, "controller", "drift.detected", cl.Desired,
				fmt.Sprintf("%s was running %s but Git says %s; re-applying", cl.Name, cl.Live, cl.Desired)); err != nil {
				return err
			}
		}
		cl.Phase = PhaseProgressing
		return c.Store.SaveCluster(ctx, cl)
	case cl.Phase == PhaseOutOfSync:
		cl.Phase = PhaseProgressing
		return c.Store.SaveCluster(ctx, cl)
	case cl.Phase == PhaseDegraded && age > backoff(cl.Attempts):
		cl.Attempts++
		return c.Store.SaveCluster(ctx, cl)
	}
	return nil
}

// backoff is how long a failing cluster waits before its probe is counted again.
func backoff(attempts int) time.Duration {
	return time.Second << min(attempts, 6)
}

func (c *Controller) promotion(ctx context.Context, id int64) error {
	p, _, err := c.Store.Promotion(ctx, id)
	if err != nil || !p.Open() || p.Status == StatusAwaiting || p.Status == StatusHalted {
		return err
	}
	fleet, err := c.Store.Fleet(ctx)
	if err != nil {
		return err
	}
	frozen, err := c.Store.Frozen(ctx)
	if err != nil {
		return err
	}
	step := Plan(p, fleet, frozen)
	for _, name := range step.Apply {
		if err := c.Store.SetDesired(ctx, name, p.Version); err != nil {
			return err
		}
		if err := c.Store.Record(ctx, "controller", "git.commit", p.Version, name+" targetRevision set to "+p.Version); err != nil {
			return err
		}
	}
	if step.Status == p.Status && step.Reason == p.Reason {
		return nil
	}
	changed := step.Status != p.Status
	p.Status, p.Reason = step.Status, step.Reason
	if err := c.Store.SavePromotion(ctx, p); err != nil || !changed {
		return err
	}
	return c.Store.Record(ctx, "controller", "promotion."+strings.ToLower(p.Status), p.Version, p.Stage+": "+p.Reason)
}
