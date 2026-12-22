package main

import (
	"context"
	"errors"
	"fmt"
	"time"
)

type Segment struct {
	Seq   int    `json:"seq"`
	Start int    `json:"start"`
	Text  string `json:"text"`
}

// Engine is the seam where a real speech-to-text model or vendor API plugs in.
type Engine interface {
	Transcribe(ctx context.Context, j Job) ([]Segment, error)
}

const (
	faultEngine  = "engine-unavailable"
	faultCorrupt = "no-audio-track"
)

// SimEngine takes PerMinute of wall time per media minute and returns placeholder passages.
type SimEngine struct{ PerMinute time.Duration }

func (e SimEngine) Transcribe(ctx context.Context, j Job) ([]Segment, error) {
	wait := e.PerMinute * time.Duration(j.Minutes)
	if j.Fault != "" {
		wait /= 4
	}
	select {
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-time.After(wait):
	}
	switch {
	case j.Fault == faultCorrupt:
		return nil, errors.New("file has no readable audio track")
	case j.Fault == faultEngine && j.Attempts == 1:
		return nil, errors.New("transcription engine returned 503")
	}
	lines := []string{
		"Good morning, and thank you for joining us.",
		"The first item today is the schedule for the coming quarter.",
		"Let me repeat that figure for the record.",
		"We will take questions after a short break.",
	}
	segs := make([]Segment, j.Minutes)
	for i := range segs {
		segs[i] = Segment{Seq: i, Start: i * 60, Text: fmt.Sprintf("%s (%s, minute %d)", lines[(int(j.ID)+i)%len(lines)], j.Customer, i+1)}
	}
	return segs, nil
}
