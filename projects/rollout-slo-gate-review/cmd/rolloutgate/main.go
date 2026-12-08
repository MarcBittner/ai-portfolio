package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"rolloutgate/internal/eval"
	"rolloutgate/internal/server"
)

//go:embed web
var web embed.FS

func port() string {
	if p := os.Getenv("PORT"); p != "" {
		return p
	}
	return "8080"
}

func main() {
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		static, _ := fs.Sub(web, "web")
		h := server.New(os.Getenv("LLM_GATEWAY_URL"), static)
		go h.Prewarm()
		fmt.Println("listening on :" + port())
		srv := &http.Server{Addr: ":" + port(), Handler: h, ReadHeaderTimeout: 5 * time.Second}
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "eval":
		rep := eval.Run()
		for _, c := range rep.Classes {
			fmt.Printf("%-7s support=%2d precision=%.3f recall=%.3f\n", c.Class, c.Support, c.Precision, c.Recall)
		}
		fmt.Printf("cases=%d culprit correct=%d gate correct=%d decoys blamed=%d PASS=%v\n", rep.Total, rep.CulpritOK, rep.GateOK, rep.DecoysBlamed, rep.Pass)
		if os.Getenv("EVAL_JSON") != "" {
			b, _ := json.MarshalIndent(rep, "", " ")
			fmt.Println(string(b))
		}
		if !rep.Pass {
			for _, c := range rep.Cases {
				if !c.OK {
					fmt.Printf("FAIL %+v\n", c)
				}
			}
			os.Exit(1)
		}
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port() + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: rolloutgate [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
