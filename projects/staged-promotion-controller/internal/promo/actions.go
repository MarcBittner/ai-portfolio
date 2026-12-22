package promo

import "context"

// The methods below are what a person can do; each one is gated and written to the audit chain.

func (c *Controller) Request(ctx context.Context, version, stage, actor string) (int64, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	known := version == BaseVersion
	for _, r := range Releases {
		known = known || r == version
	}
	if !known {
		return 0, refuse("unknown release %q", version)
	}
	fleet, err := c.Store.Fleet(ctx)
	if err != nil {
		return 0, err
	}
	promos, err := c.Store.Promotions(ctx)
	if err != nil {
		return 0, err
	}
	if err := CanPromote(version, stage, fleet, promos); err != nil {
		_ = c.Store.Record(ctx, actor, "promotion.refused", version, err.Error())
		return 0, err
	}
	p := Promotion{Version: version, Stage: stage, Status: StatusRolling, RequestedBy: actor}
	if NeedsApproval(stage) {
		p.Status, p.Reason = StatusAwaiting, "production changes need a second person"
	}
	previous := BaseVersion
	for _, cl := range fleet {
		if cl.Stage == stage {
			previous = cl.Desired
			break
		}
	}
	id, err := c.Store.CreatePromotion(ctx, p, previous)
	if err != nil {
		return 0, err
	}
	return id, c.Store.Record(ctx, actor, "promotion.requested", version, "to "+stage)
}

func (c *Controller) Approve(ctx context.Context, id int64, actor string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	p, _, err := c.Store.Promotion(ctx, id)
	if err != nil {
		return err
	}
	if err := CanApprove(p, actor); err != nil {
		_ = c.Store.Record(ctx, actor, "approval.refused", p.Version, err.Error())
		return err
	}
	p.Status, p.Reason, p.ApprovedBy = StatusRolling, "approved", actor
	if err := c.Store.SavePromotion(ctx, p); err != nil {
		return err
	}
	return c.Store.Record(ctx, actor, "promotion.approved", p.Version, "to "+p.Stage)
}

// Rollback reverts Git for every cluster this promotion touched. It needs no second approval: it restores a verified version.
func (c *Controller) Rollback(ctx context.Context, id int64, actor string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	p, previous, err := c.Store.Promotion(ctx, id)
	if err != nil {
		return err
	}
	if !p.Open() {
		return refuse("promotion %d is already closed", id)
	}
	fleet, err := c.Store.Fleet(ctx)
	if err != nil {
		return err
	}
	for _, cl := range fleet {
		if cl.Stage == p.Stage && cl.Desired == p.Version {
			if err := c.Store.SetDesired(ctx, cl.Name, previous); err != nil {
				return err
			}
		}
	}
	p.Status, p.Reason = StatusRolledBack, "reverted to "+previous
	if err := c.Store.SavePromotion(ctx, p); err != nil {
		return err
	}
	return c.Store.Record(ctx, actor, "promotion.rolledback", p.Version, p.Stage+" reverted to "+previous)
}

func (c *Controller) Freeze(ctx context.Context, region string, on bool, actor string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if err := c.Store.SetFreeze(ctx, region, on); err != nil {
		return err
	}
	action := "freeze.lifted"
	if on {
		action = "freeze.set"
	}
	return c.Store.Record(ctx, actor, action, "", region)
}

// HandEdit simulates someone changing a live cluster without going through Git.
func (c *Controller) HandEdit(ctx context.Context, name, actor string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	cl, _, err := c.Store.Cluster(ctx, name)
	if err != nil {
		return refuse("no cluster %q", name)
	}
	if cl.Phase != PhaseHealthy {
		return refuse("%s is still changing; wait until it is Healthy", name)
	}
	cl.Live = cl.Desired + "-hotfix"
	if err := c.Store.SaveCluster(ctx, cl); err != nil {
		return err
	}
	return c.Store.Record(ctx, actor, "cluster.hand-edit", cl.Desired, name+" image changed by hand, outside Git")
}

func (c *Controller) Reset(ctx context.Context) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.Store.Reset(ctx)
}
