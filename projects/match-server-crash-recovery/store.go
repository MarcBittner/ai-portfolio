package main

import (
	"context"
	"strconv"

	"github.com/redis/go-redis/v9"
)

// Match is what the store holds about one running match.
type Match struct {
	Epoch    int64
	Owner    int
	Interval int // ticks between saves
	State    []byte
	Writes   int64
	Refused  int64
	Applied  int // the interval in force at the last save
}

// Store is the one place the match servers share. Ownership is a single field,
// and it changes together with its number inside one Redis script.
type Store struct {
	rdb *redis.Client
	// skipFence exists so that a test can show what the check prevents.
	skipFence bool
}

func OpenStore(url string) (*Store, error) {
	opt, err := redis.ParseURL(url)
	if err != nil {
		return nil, err
	}
	opt.PoolSize = 4
	return &Store{rdb: redis.NewClient(opt)}, nil
}

func key(room string) string { return "match:" + room }

func beatKey(room string, slot int) string { return "beat:" + room + ":" + strconv.Itoa(slot) }

const keepSeconds = 600

func (s *Store) Ping(ctx context.Context) error { return s.rdb.Ping(ctx).Err() }

func (s *Store) Create(ctx context.Context, room string, owner, interval int, state []byte) error {
	p := s.rdb.TxPipeline()
	p.Del(ctx, key(room))
	p.HSet(ctx, key(room), "epoch", 1, "owner", owner, "interval", interval, "state", state,
		"writes", 1, "refused", 0, "applied", interval)
	p.Expire(ctx, key(room), keepSeconds*1e9)
	_, err := p.Exec(ctx)
	return err
}

// Every attempt counts as a write, also a refused one: a price list for
// conditional writes charges for both.
var saveScript = redis.NewScript(`
local cur = redis.call('HGET', KEYS[1], 'epoch')
if not cur then return {0, 0} end
redis.call('HINCRBY', KEYS[1], 'writes', 1)
if ARGV[4] == '1' and ARGV[1] ~= cur then
  redis.call('HINCRBY', KEYS[1], 'refused', 1)
  return {0, tonumber(cur)}
end
redis.call('HSET', KEYS[1], 'state', ARGV[2], 'applied', ARGV[3])
return {1, tonumber(cur)}
`)

// Save writes the match only if epoch is still the current number. It returns
// whether the write landed and the number the store holds.
func (s *Store) Save(ctx context.Context, room string, epoch int64, interval int, state []byte) (bool, int64, error) {
	fence := "1"
	if s.skipFence {
		fence = "0"
	}
	res, err := saveScript.Run(ctx, s.rdb, []string{key(room)}, epoch, state, interval, fence).Int64Slice()
	if err != nil {
		return false, 0, err
	}
	return res[0] == 1, res[1], nil
}

var moveScript = redis.NewScript(`
if redis.call('HGET', KEYS[1], 'epoch') ~= ARGV[1] then return 0 end
redis.call('HSET', KEYS[1], 'owner', ARGV[2])
return redis.call('HINCRBY', KEYS[1], 'epoch', 1)
`)

// Move hands the match to another server if nobody has moved it since from.
func (s *Store) Move(ctx context.Context, room string, from int64, owner int) (int64, bool, error) {
	n, err := moveScript.Run(ctx, s.rdb, []string{key(room)}, from, owner).Int64()
	if err != nil {
		return 0, false, err
	}
	return n, n != 0, nil
}

func (s *Store) Load(ctx context.Context, room string) (Match, error) {
	v, err := s.rdb.HGetAll(ctx, key(room)).Result()
	if err != nil {
		return Match{}, err
	}
	if len(v) == 0 {
		return Match{}, redis.Nil
	}
	num := func(f string) int64 { n, _ := strconv.ParseInt(v[f], 10, 64); return n }
	return Match{
		Epoch: num("epoch"), Owner: int(num("owner")), Interval: int(num("interval")),
		State: []byte(v["state"]), Writes: num("writes"), Refused: num("refused"),
		Applied: int(num("applied")),
	}, nil
}

// Assignment is the cheap part of Load, read by every server on every tick.
func (s *Store) Assignment(ctx context.Context, room string) (owner int, epoch int64, interval int, err error) {
	v, err := s.rdb.HMGet(ctx, key(room), "owner", "epoch", "interval").Result()
	if err != nil {
		return 0, 0, 0, err
	}
	var n [3]int64
	for i, x := range v {
		str, ok := x.(string)
		if !ok {
			return 0, 0, 0, redis.Nil
		}
		n[i], _ = strconv.ParseInt(str, 10, 64)
	}
	return int(n[0]), n[1], int(n[2]), nil
}

func (s *Store) SetInterval(ctx context.Context, room string, ticks int) error {
	return s.rdb.HSet(ctx, key(room), "interval", ticks).Err()
}

// Beat records a heartbeat, in milliseconds.
func (s *Store) Beat(ctx context.Context, room string, slot int, ms int64) error {
	return s.rdb.Set(ctx, beatKey(room, slot), ms, keepSeconds*1e9).Err()
}

func (s *Store) LastBeat(ctx context.Context, room string, slot int) int64 {
	n, _ := s.rdb.Get(ctx, beatKey(room, slot)).Int64()
	return n
}

func (s *Store) forgetBeat(ctx context.Context, room string, slot int) {
	_ = s.rdb.Del(ctx, beatKey(room, slot)).Err()
}

func (s *Store) Delete(ctx context.Context, room string) error {
	return s.rdb.Del(ctx, key(room), beatKey(room, 0), beatKey(room, 1), beatKey(room, 2)).Err()
}
