package unraid

import (
	"encoding/xml"
	"fmt"
	"os"
	"path/filepath"
)

const TemplatesUserDir = "/boot/config/plugins/dockerMan/templates-user"

// Template mirrors Unraid dockerMan user template XML (Container version 2).
type Template struct {
	XMLName      xml.Name `xml:"Container"`
	Version      string   `xml:"version,attr"`
	Name         string   `xml:"Name"`
	Repository   string   `xml:"Repository"`
	Registry     string   `xml:"Registry"`
	Network      string   `xml:"Network"`
	WebUI        string   `xml:"WebUI"`
	Icon         string   `xml:"Icon"`
	Shell        string   `xml:"Shell"`
	Privileged   bool     `xml:"Privileged"`
	ExtraParams  string   `xml:"ExtraParams"`
	PostArgs     string   `xml:"PostArgs"`
	Overview     string   `xml:"Overview"`
	Configs      []Config `xml:"Config"`
}

type Config struct {
	Name        string `xml:"Name,attr"`
	Target      string `xml:"Target,attr"`
	Default     string `xml:"Default,attr"`
	Mode        string `xml:"Mode,attr"`
	Description string `xml:"Description,attr"`
	Type        string `xml:"Type,attr"`
	Display     string `xml:"Display,attr"`
	Required    bool   `xml:"Required,attr"`
	Mask        bool   `xml:"Mask,attr"`
}

func LoadTemplate(path string) (*Template, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read template %s: %w", path, err)
	}
	var t Template
	if err := xml.Unmarshal(data, &t); err != nil {
		return nil, fmt.Errorf("parse template %s: %w", path, err)
	}
	return &t, nil
}

func (t *Template) Write(path string) error {
	data, err := xml.MarshalIndent(t, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal template: %w", err)
	}
	out := append([]byte(`<?xml version="1.0"?>`+"\n"), data...)
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, out, 0o600)
}

func TemplateFilename(containerName string) string {
	safe := filepath.Base(containerName)
	return fmt.Sprintf("my-%s.xml", safe)
}
