package place

import (
	"encoding/xml"
	"fmt"
)

type unit struct {
	Unit  string `xml:"unit,attr"`
	Value int    `xml:",chardata"`
}

type domain struct {
	XMLName xml.Name `xml:"domain"`
	Type    string   `xml:"type,attr"`
	Name    string   `xml:"name"`
	Memory  unit     `xml:"memory"`
	VCPU    int      `xml:"vcpu"`
	OS      struct {
		Type struct {
			Arch    string `xml:"arch,attr"`
			Machine string `xml:"machine,attr"`
			Value   string `xml:",chardata"`
		} `xml:"type"`
	} `xml:"os"`
	CPU struct {
		Mode  string `xml:"mode,attr"`
		Model string `xml:"model"`
	} `xml:"cpu"`
}

// DomainXML renders the libvirt definition a host would receive for this VM.
func DomainXML(v VM) string {
	d := domain{Type: "kvm", Name: v.Name, Memory: unit{"GiB", v.MemGB}, VCPU: v.VCPU}
	d.OS.Type.Arch, d.OS.Type.Machine, d.OS.Type.Value = "x86_64", "q35", "hvm"
	// A named baseline model, never host-passthrough, so the guest can move between hosts.
	d.CPU.Mode, d.CPU.Model = "custom", fmt.Sprintf("x86-64-v%d", max(v.CPULevel, 2))
	b, _ := xml.MarshalIndent(d, "", "  ")
	return string(b)
}
