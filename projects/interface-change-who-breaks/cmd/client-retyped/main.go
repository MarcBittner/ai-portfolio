// Command client-retyped is a team program built from the new version (retyped field) of the interface file.
package main

import (
	"fmt"

	pb "interfacechange/gen/retyped/connection/v1"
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
			r.Reads["speed"] = fmt.Sprintf("speed %s", got.GetSpeedText())
			r.Unknown(got)
		}
	} else {
		r.Calls++
		got, err := c.CreateConnection(ctx, &pb.CreateConnectionRequest{Site: "Site B", SpeedText: "500 Mbps"})
		if err != nil {
			r.Fail(err)
		} else {
			r.Reads["created"] = "created"
			r.Reads["speed"] = fmt.Sprintf("speed %s", got.GetSpeedText())
			r.Unknown(got)
		}
	}
	team.Print(r)
}
