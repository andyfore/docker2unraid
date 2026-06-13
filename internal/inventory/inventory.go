package inventory

import (
	"fmt"
	"os/exec"
	"strings"
)

// Container is a minimal runtime record from docker ps / inspect on Unraid.
type Container struct {
	Name    string
	Image   string
	Status  string
	Ports   []string
	Network string
}

// FromSSH lists running containers on the Unraid host via SSH (read-only).
func FromSSH(host string) ([]Container, error) {
	if host == "" {
		return nil, fmt.Errorf("host is required for inventory")
	}
	cmd := exec.Command("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
		fmt.Sprintf("root@%s", host),
		`docker ps -a --format '{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}'`)
	out, err := cmd.CombinedOutput()
	if err != nil {
		return nil, fmt.Errorf("ssh inventory: %w: %s", err, strings.TrimSpace(string(out)))
	}
	var containers []Container
	for _, line := range strings.Split(strings.TrimSpace(string(out)), "\n") {
		if line == "" {
			continue
		}
		parts := strings.SplitN(line, "|", 4)
		if len(parts) < 3 {
			continue
		}
		c := Container{Name: parts[0], Image: parts[1], Status: parts[2]}
		if len(parts) == 4 {
			c.Ports = strings.Split(parts[3], ",")
		}
		containers = append(containers, c)
	}
	return containers, nil
}
