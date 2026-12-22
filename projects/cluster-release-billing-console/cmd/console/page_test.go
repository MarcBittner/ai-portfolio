package main

import (
	"os"
	"strings"
	"testing"
)

// The page's hint asks for a region on the wrong cloud, so the list must offer every region.
func TestRegionListOffersOtherCloudsRegions(t *testing.T) {
	page, err := os.ReadFile("web/index.html")
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(page), "Object.values(S.regions).flat()") {
		t.Fatal("region list is limited to the selected cloud")
	}
}
