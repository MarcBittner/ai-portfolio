// Command client-v1 is a team program built from the first version of the interface file.
package main

import (
	"fmt"

	pb "interfacechange/gen/v1/connection/v1"
	"interfacechange/internal/team"
)

func main() {
	f := team.Parse()
	cc, ctx, cancel := team.Dial(f.Addr)
	defer cancel()
	defer cc.Close()
	c := pb.NewConnectionServiceClient(cc)
	r := team.Report{Reads: map[string]string{}}
	r.Calls++
	got, err := c.GetConnection(ctx, &pb.GetConnectionRequest{Id: "conn-1"})
	if err != nil {
		r.Fail(err)
	} else {
		r.Reads["speed"] = fmt.Sprintf("speed %d Mbps", got.GetSpeedMbps())
		r.Unknown(got)
	}
	team.Print(r)
}
