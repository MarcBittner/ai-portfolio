// Package vault envelope-encrypts submitted source: one data key per job, wrapped by a
// versioned key-encryption key. The key ring stands in for a cloud KMS.
package vault

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"errors"
	"sync"
)

var (
	ErrShredded = errors.New("data key destroyed: source is unrecoverable")
	ErrDenied   = errors.New("capability does not allow this")
)

type KMS struct {
	mu   sync.Mutex
	keys [][]byte
}

func random(n int) []byte {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return b
}

func NewKMS() *KMS { return &KMS{keys: [][]byte{random(32)}} }

// Rotate adds a new primary key version.
func (k *KMS) Rotate() int {
	k.mu.Lock()
	defer k.mu.Unlock()
	k.keys = append(k.keys, random(32))
	return len(k.keys)
}

func gcm(key []byte) cipher.AEAD {
	b, err := aes.NewCipher(key)
	if err != nil {
		panic(err)
	}
	a, err := cipher.NewGCM(b)
	if err != nil {
		panic(err)
	}
	return a
}

func seal(key, plain, aad []byte) []byte {
	a := gcm(key)
	n := random(a.NonceSize())
	return a.Seal(n, n, plain, aad)
}

func open(key, box, aad []byte) ([]byte, error) {
	a := gcm(key)
	if len(box) < a.NonceSize() {
		return nil, errors.New("short ciphertext")
	}
	return a.Open(nil, box[:a.NonceSize()], box[a.NonceSize():], aad)
}

func (k *KMS) wrap(dek []byte, job string) ([]byte, int) {
	k.mu.Lock()
	defer k.mu.Unlock()
	v := len(k.keys)
	return seal(k.keys[v-1], dek, []byte(job)), v
}

func (k *KMS) unwrap(box []byte, v int, job string) ([]byte, error) {
	k.mu.Lock()
	defer k.mu.Unlock()
	if v < 1 || v > len(k.keys) {
		return nil, errors.New("unknown key version")
	}
	return open(k.keys[v-1], box, []byte(job))
}

// Capability is what a component holds: one role, one job.
type Capability struct{ Role, Job string }

// Sealed is a job's source at rest. The file name and job id are bound as associated data,
// so ciphertext cannot be moved between jobs.
type Sealed struct {
	mu      sync.Mutex
	Job     string
	Wrapped []byte
	Version int
	Files   map[string][]byte
}

func Seal(k *KMS, job string, files map[string][]byte) *Sealed {
	dek := random(32)
	s := &Sealed{Job: job, Files: map[string][]byte{}}
	for name, b := range files {
		s.Files[name] = seal(dek, b, []byte(job+"/"+name))
	}
	s.Wrapped, s.Version = k.wrap(dek, job)
	return s
}

// Open decrypts one file; only the hunter capability issued for this job may.
func (s *Sealed) Open(k *KMS, c Capability, name string) ([]byte, error) {
	if c.Role != "hunter" || c.Job != s.Job {
		return nil, ErrDenied
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.Wrapped == nil {
		return nil, ErrShredded
	}
	dek, err := k.unwrap(s.Wrapped, s.Version, s.Job)
	if err != nil {
		return nil, err
	}
	return open(dek, s.Files[name], []byte(s.Job+"/"+name))
}

// Rewrap moves the data key to the primary key version without touching any file ciphertext.
func (s *Sealed) Rewrap(k *KMS) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.Wrapped == nil {
		return ErrShredded
	}
	dek, err := k.unwrap(s.Wrapped, s.Version, s.Job)
	if err != nil {
		return err
	}
	s.Wrapped, s.Version = k.wrap(dek, s.Job)
	return nil
}

func (s *Sealed) Shred() {
	s.mu.Lock()
	defer s.mu.Unlock()
	clear(s.Wrapped)
	s.Wrapped = nil
}

func (s *Sealed) State() (version int, shredded bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.Version, s.Wrapped == nil
}
