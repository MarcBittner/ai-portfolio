// Package team is what the four team programs share: how they are started and how they report.
package team

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"sort"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/status"
	"google.golang.org/protobuf/encoding/protowire"
	"google.golang.org/protobuf/proto"
)

// Report is what one run of a team program prints.
type Report struct {
	Reads map[string]string `json:"reads"`
	Error string            `json:"error,omitempty"`
	Saw   string            `json:"saw,omitempty"`
	Aside []string          `json:"aside,omitempty"`
	Calls int               `json:"calls"`

	First  string `json:"first,omitempty"`
	Second string `json:"second,omitempty"`
	Other  string `json:"other,omitempty"`
}

// Flags holds the command line of a team program.
type Flags struct {
	Addr, Team string
	Close      bool
	Twice      bool
}

// Parse reads the command line.
func Parse() Flags {
	var f Flags
	flag.StringVar(&f.Addr, "addr", "", "address of the service")
	flag.StringVar(&f.Team, "team", "", "billing, support or orders")
	flag.BoolVar(&f.Close, "close", true, "support closes the connection")
	flag.BoolVar(&f.Twice, "twice", false, "send one create request twice at once")
	flag.Parse()
	return f
}

// Dial opens a gRPC connection inside the container.
func Dial(addr string) (*grpc.ClientConn, context.Context, context.CancelFunc) {
	cc, err := grpc.NewClient(addr, grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	return cc, ctx, cancel
}

// Fail records a call that returned an error.
func (r *Report) Fail(err error) {
	r.Error = Describe(err)
}

// Describe writes a gRPC error the way the program received it.
func Describe(err error) string {
	s := status.Convert(err)
	return s.Code().String() + ": " + s.Message()
}

// Unknown notes the fields that arrived and that this program could not place.
func (r *Report) Unknown(m proto.Message) {
	b := m.ProtoReflect().GetUnknown()
	for len(b) > 0 {
		num, typ, n := protowire.ConsumeField(b)
		if n < 0 {
			break
		}
		kind := "a number"
		if typ == protowire.BytesType {
			kind = "text"
		}
		r.Aside = append(r.Aside, fmt.Sprintf("field %d (%s)", num, kind))
		b = b[n:]
	}
	sort.Strings(r.Aside)
}

// Print writes the report and ends the program.
func Print(r Report) {
	if err := json.NewEncoder(os.Stdout).Encode(r); err != nil {
		os.Exit(1)
	}
}
