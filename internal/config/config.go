package config

import (
	"fmt"
	"os"

	"gopkg.in/yaml.v3"
)

// File holds optional user overrides for reconcile and adoption.
type File struct {
	Stack        string                     `yaml:"stack"`
	Paths        Paths                      `yaml:"paths"`
	Skip         []string                   `yaml:"skip"`
	Only         []string                   `yaml:"only"`
	Existing     map[string]ExistingService `yaml:"existing"`
	Replace      []ReplaceRule              `yaml:"replace"`
	DockerSocket DockerSocket               `yaml:"docker_socket"`
	PathAliases  map[string]string          `yaml:"path_aliases"`
}

type Paths struct {
	AppdataBase string `yaml:"appdata_base"`
}

type ExistingService struct {
	Match      MatchSpec      `yaml:"match"`
	Connection ConnectionSpec `yaml:"connection"`
}

type MatchSpec struct {
	Name  string `yaml:"name"`
	Image string `yaml:"image"`
}

type ConnectionSpec struct {
	Host string `yaml:"host"`
	Port int    `yaml:"port"`
}

type ReplaceRule struct {
	MatchName      string `yaml:"match_name"`
	ComposeService string `yaml:"compose_service"`
}

type DockerSocket struct {
	Mode      string `yaml:"mode"`
	HostMount string `yaml:"host_mount"`
	ProxyHost string `yaml:"proxy_host"`
}

func Load(path string) (*File, error) {
	if path == "" {
		return &File{}, nil
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read config: %w", err)
	}
	var f File
	if err := yaml.Unmarshal(data, &f); err != nil {
		return nil, fmt.Errorf("parse config: %w", err)
	}
	return &f, nil
}
