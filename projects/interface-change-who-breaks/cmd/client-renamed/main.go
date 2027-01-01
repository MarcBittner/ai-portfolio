// Command client-renamed is a team program built from the new version (renamed field) of the interface file.
package main

import (
	"fmt"

	pb "interfacechange/gen/renamed/connection/v1"
	"interfacechange/internal/team"
)

func main() {
	f := team.Parse()
	cc, ctx, cancel := team.Dial(f.Addr)
	defer cancel()
	defer cc.Close()
	c := pb.NewConnectionServiceClient(cc)
	r := team.Report{Reads: map[string]string{}}
	if f.Team == "billing" {
		r.Calls++
		got, err := c.GetConnection(ctx, &pb.GetConnectionRequest{Id: "conn-1"})
		if err != nil {
			r.Fail(err)
		} else {
			r.Reads["speed"] = fmt.Sprintf("speed %d Mbps", got.GetBandwidthMbps())
			r.Unknown(got)
		}
	} else {
		r.Calls++
		got, err := c.CreateConnection(ctx, &pb.CreateConnectionRequest{Site: "Site B", BandwidthMbps: 500})
		if err != nil {
			r.Fail(err)
		} else {
			r.Reads["created"] = "created"
			r.Reads["speed"] = fmt.Sprintf("speed %d Mbps", got.GetBandwidthMbps())
			r.Unknown(got)
		}
	}
	team.Print(r)
}
