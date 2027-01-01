package lab

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"

	"google.golang.org/protobuf/proto"
	"google.golang.org/protobuf/reflect/protodesc"
	"google.golang.org/protobuf/reflect/protoreflect"
	"google.golang.org/protobuf/types/descriptorpb"
)

// Finding is one line of `buf breaking`.
type Finding struct {
	Rule    string `json:"type"`
	Message string `json:"message"`
}

func (l *Lab) buf(ctx context.Context, variant string, args ...string) ([]byte, []byte, error) {
	cmd := exec.CommandContext(ctx, "buf", args...)
	cmd.Dir = filepath.Join(l.protos, variant)
	cmd.Env = append(os.Environ(), "HOME="+l.cache, "BUF_CACHE_DIR="+l.cache)
	var out, errOut bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &errOut
	err := cmd.Run()
	return out.Bytes(), errOut.Bytes(), err
}

// describe compiles one version of the interface file into the description the service runs on.
func (l *Lab) describe(ctx context.Context, variant string) (protoreflect.ServiceDescriptor, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if d := l.described[variant]; d != nil {
		return d, nil
	}
	out, errOut, err := l.buf(ctx, variant, "build", ".", "-o", "-#format=binpb")
	if err != nil {
		return nil, fmt.Errorf("buf build %s: %w %s", variant, err, errOut)
	}
	var set descriptorpb.FileDescriptorSet
	if err := proto.Unmarshal(out, &set); err != nil {
		return nil, err
	}
	files, err := protodesc.NewFiles(&set)
	if err != nil {
		return nil, err
	}
	d, err := files.FindDescriptorByName("connection.v1.ConnectionService")
	if err != nil {
		return nil, err
	}
	sd, ok := d.(protoreflect.ServiceDescriptor)
	if !ok {
		return nil, errors.New("ConnectionService is not a service")
	}
	l.described[variant] = sd
	return sd, nil
}

// breaking runs `buf breaking` on one rule set. Exit status 100 means it found something.
func (l *Lab) breaking(ctx context.Context, variant, base, set string) ([]Finding, error) {
	out, errOut, err := l.buf(ctx, variant, "breaking", ".", "--against", "../"+base,
		"--config", `{"version":"v2","breaking":{"use":["`+set+`"]}}`, "--error-format=json")
	var exit *exec.ExitError
	if err != nil && (!errors.As(err, &exit) || exit.ExitCode() != 100) {
		return nil, fmt.Errorf("buf breaking %s: %w %s", variant, err, errOut)
	}
	found := []Finding{}
	lines := bufio.NewScanner(bytes.NewReader(out))
	for lines.Scan() {
		var f Finding
		if err := json.Unmarshal(lines.Bytes(), &f); err != nil {
			return nil, fmt.Errorf("buf output: %w", err)
		}
		found = append(found, f)
	}
	return found, lines.Err()
}
