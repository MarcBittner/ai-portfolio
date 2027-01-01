package lab

import (
	"context"
	"crypto/sha256"
	"fmt"
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/status"
	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/proto"
	"google.golang.org/protobuf/reflect/protoreflect"
	"google.golang.org/protobuf/types/dynamicpb"
)

// connection is what the made-up service stores, whatever its interface file calls it.
type connection struct {
	id, site, status, region string
	speed, priceCents        int32
}

type createEntry struct {
	content [32]byte
	done    chan struct{}
	id      string
}

// service is one running copy of the connection service, described by one version of the file.
type service struct {
	desc protoreflect.ServiceDescriptor
	work time.Duration

	mu         sync.Mutex
	rows       map[string]*connection
	keys       map[string]*createEntry
	made       int
	overlapped bool

	grpc     *grpc.Server
	http     *http.Server
	conn     *grpc.ClientConn
	grpcAddr string
	jsonURL  string
}

func start(desc protoreflect.ServiceDescriptor) (*service, error) {
	s := &service{
		desc: desc,
		work: 200 * time.Millisecond,
		rows: map[string]*connection{"conn-1": {id: "conn-1", site: "Site A", status: "active", region: "eu-west", speed: 1000, priceCents: 24900}},
		keys: map[string]*createEntry{},
		grpc: grpc.NewServer(),
	}
	sd := grpc.ServiceDesc{ServiceName: string(desc.FullName()), HandlerType: (*any)(nil)}
	methods := desc.Methods()
	for i := range methods.Len() {
		m := methods.Get(i)
		sd.Methods = append(sd.Methods, grpc.MethodDesc{
			MethodName: string(m.Name()),
			Handler: func(_ any, _ context.Context, decode func(any) error, _ grpc.UnaryServerInterceptor) (any, error) {
				in := dynamicpb.NewMessage(m.Input())
				if err := decode(in); err != nil {
					return nil, err
				}
				return s.handle(m, in)
			},
		})
	}
	s.grpc.RegisterService(&sd, s)

	gl, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	go func() { _ = s.grpc.Serve(gl) }()
	s.grpcAddr = gl.Addr().String()

	s.conn, err = grpc.NewClient(s.grpcAddr, grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		s.stop()
		return nil, err
	}
	hl, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		s.stop()
		return nil, err
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /v1/connections/{id}", s.asJSON)
	s.http = &http.Server{Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	go func() { _ = s.http.Serve(hl) }()
	s.jsonURL = "http://" + hl.Addr().String() + "/v1/connections/conn-1"
	return s, nil
}

func (s *service) stop() {
	if s.http != nil {
		_ = s.http.Close()
	}
	if s.conn != nil {
		_ = s.conn.Close()
	}
	s.grpc.Stop()
}

// asJSON is the HTTP front: it calls the service over gRPC and writes the answer as protobuf JSON.
func (s *service) asJSON(w http.ResponseWriter, r *http.Request) {
	m := s.desc.Methods().ByName("GetConnection")
	in, out := dynamicpb.NewMessage(m.Input()), dynamicpb.NewMessage(m.Output())
	in.Set(m.Input().Fields().ByName("id"), protoreflect.ValueOfString(r.PathValue("id")))
	if err := s.conn.Invoke(r.Context(), "/"+string(s.desc.FullName())+"/GetConnection", in, out); err != nil {
		http.Error(w, status.Convert(err).Message(), http.StatusFailedDependency)
		return
	}
	b, err := protojson.Marshal(out)
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	// protojson varies its spacing on purpose; the page shows the body, so it is made steady.
	w.Header().Set("Content-Type", "application/json")
	_, _ = w.Write([]byte(strings.ReplaceAll(strings.ReplaceAll(string(b), ", ", ","), ": ", ":")))
}

func text(m *dynamicpb.Message, name protoreflect.Name) string {
	fd := m.Descriptor().Fields().ByName(name)
	if fd == nil || !m.Has(fd) {
		return ""
	}
	return m.Get(fd).String()
}

// speedOf reads the speed from a request under whichever field this version of the file gives it.
func speedOf(m *dynamicpb.Message) int32 {
	for _, name := range []protoreflect.Name{"speed_mbps", "bandwidth_mbps", "speed_text"} {
		v := text(m, name)
		if n, err := strconv.ParseInt(strings.TrimSuffix(v, " Mbps"), 10, 32); err == nil && n > 0 {
			return int32(n)
		}
	}
	return 0
}

// answer fills the response by field name, as a handler written for this version would.
func answer(md protoreflect.MessageDescriptor, c connection) *dynamicpb.Message {
	m := dynamicpb.NewMessage(md)
	fields := md.Fields()
	for i := range fields.Len() {
		fd := fields.Get(i)
		var v any
		switch fd.Name() {
		case "id":
			v = c.id
		case "site":
			v = c.site
		case "status":
			v = c.status
		case "region":
			v = c.region
		case "speed_mbps", "bandwidth_mbps":
			v = c.speed
			if fd.Kind() == protoreflect.StringKind {
				v = fmt.Sprintf("%d Mbps", c.speed)
			}
		case "speed_text":
			v = fmt.Sprintf("%d Mbps", c.speed)
		case "monthly_price_cents":
			v = c.priceCents
		}
		if v != nil {
			m.Set(fd, protoreflect.ValueOf(v))
		}
	}
	return m
}

func (s *service) handle(m protoreflect.MethodDescriptor, in *dynamicpb.Message) (proto.Message, error) {
	switch m.Name() {
	case "CreateConnection":
		return s.create(m, in)
	case "GetConnection", "CloseConnection":
		s.mu.Lock()
		defer s.mu.Unlock()
		row := s.rows[text(in, "id")]
		if row == nil {
			return nil, status.Error(codes.NotFound, "no such connection")
		}
		if m.Name() == "CloseConnection" {
			row.status = "closed"
		}
		return answer(m.Output(), *row), nil
	}
	return nil, status.Error(codes.Unimplemented, "not served")
}

// create does the work once per request key, also when the second request arrives during the first.
func (s *service) create(m protoreflect.MethodDescriptor, in *dynamicpb.Message) (proto.Message, error) {
	speed, site, key := speedOf(in), text(in, "site"), text(in, "request_key")
	if speed == 0 {
		return nil, status.Error(codes.InvalidArgument, "speed is required")
	}
	content := sha256.Sum256(fmt.Appendf(nil, "%q %d", site, speed))

	s.mu.Lock()
	entry := s.keys[key]
	if key != "" && entry != nil {
		select {
		case <-entry.done:
		default:
			s.overlapped = s.overlapped || entry.content == content
		}
		s.mu.Unlock()
		if entry.content != content {
			return nil, status.Error(codes.AlreadyExists, "this request key was already used with other content")
		}
		<-entry.done
		s.mu.Lock()
		defer s.mu.Unlock()
		return answer(m.Output(), *s.rows[entry.id]), nil
	}
	entry = &createEntry{content: content, done: make(chan struct{})}
	if key != "" {
		s.keys[key] = entry
	}
	s.mu.Unlock()

	time.Sleep(s.work) // making a connection takes a moment, which is when a retry tends to arrive

	s.mu.Lock()
	defer s.mu.Unlock()
	s.made++
	row := &connection{id: fmt.Sprintf("conn-%d", len(s.rows)+1), site: site, status: "active", region: "eu-west", speed: speed, priceCents: speed * 25}
	s.rows[row.id] = row
	entry.id = row.id
	close(entry.done)
	return answer(m.Output(), *row), nil
}
