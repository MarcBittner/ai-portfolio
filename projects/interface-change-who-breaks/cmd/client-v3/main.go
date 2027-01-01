// Command client-v3 is a team program built from the current version of the interface file.
package main

import (
	"context"
	"fmt"
	"sync"

	pb "interfacechange/gen/v3/connection/v1"
	"interfacechange/internal/team"
)

func main() {
	f := team.Parse()
	cc, ctx, cancel := team.Dial(f.Addr)
	defer cancel()
	defer cc.Close()
	c := pb.NewConnectionServiceClient(cc)
	r := team.Report{Reads: map[string]string{}}
	if f.Twice {
		twice(ctx, c, &r)
		team.Print(r)
		return
	}
	r.Calls++
	got, err := c.CreateConnection(ctx, &pb.CreateConnectionRequest{Site: "Site B", SpeedMbps: 500})
	if err != nil {
		r.Fail(err)
	} else {
		r.Reads["created"] = "created"
		r.Reads["speed"] = fmt.Sprintf("speed %d Mbps", got.GetSpeedMbps())
		r.Unknown(got)
	}
	team.Print(r)
}

// twice sends the same create request two times at once, then the same key with another speed.
func twice(ctx context.Context, c pb.ConnectionServiceClient, r *team.Report) {
	send := func(speed int32) string {
		got, err := c.CreateConnection(ctx, &pb.CreateConnectionRequest{RequestKey: "order-77", Site: "Site B", SpeedMbps: speed})
		if err != nil {
			return team.Describe(err)
		}
		return got.GetId()
	}
	var wg sync.WaitGroup
	var answers [2]string
	for i := range answers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			answers[i] = send(500)
		}()
	}
	wg.Wait()
	r.First, r.Second, r.Other = answers[0], answers[1], send(900)
	r.Calls = 3
}
