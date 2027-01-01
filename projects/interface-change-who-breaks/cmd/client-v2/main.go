// Command client-v2 is a team program built from the second version of the interface file.
package main

import (
	"fmt"

	pb "interfacechange/gen/v2/connection/v1"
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
		team.Print(r)
		return
	}
	r.Reads["status"] = fmt.Sprintf("status %s", got.GetStatus())
	r.Unknown(got)
	if f.Close {
		r.Calls++
		if _, err := c.CloseConnection(ctx, &pb.CloseConnectionRequest{Id: "conn-1"}); err != nil {
			r.Fail(err)
		} else {
			r.Reads["close"] = "close worked"
		}
	}
	team.Print(r)
}
