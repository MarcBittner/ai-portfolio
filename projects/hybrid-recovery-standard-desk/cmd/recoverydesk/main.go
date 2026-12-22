// Command recoverydesk serves the desk, or checks a Terraform plan in a pipeline:
//
//	recoverydesk check plan.json
package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"

	"recoverydesk/internal/plancheck"
	"recoverydesk/internal/web"
)

func check(path string) int {
	b, err := os.ReadFile(path)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 2
	}
	r, err := plancheck.Check(b)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 2
	}
	for _, v := range r.Violations {
		fmt.Printf("%s: %s: %s\n", v.Address, v.Rule, v.Message)
	}
	fmt.Printf("%d resources checked, %d violations\n", r.Checked, len(r.Violations))
	if len(r.Violations) > 0 {
		return 1
	}
	return 0
}

func main() {
	if len(os.Args) == 3 && os.Args[1] == "check" {
		os.Exit(check(os.Args[2]))
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: web.Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
