package adopt

import (
	"fmt"

	composetypes "github.com/compose-spec/compose-go/v2/types"

	"github.com/andyfore/docker2unraid/internal/config"
	"github.com/andyfore/docker2unraid/internal/unraid"
)

type Result struct {
	Service  string
	Template unraid.Template
	Adopted  []string
	Updated  []string
	Added    []string
	Warnings []string
}

// MergeReplace overlays compose-derived baseline with existing template values.
func MergeReplace(composeService string, svc composetypes.ServiceConfig, existing *unraid.Template, cfg *config.File) (*Result, error) {
	if existing == nil {
		return nil, fmt.Errorf("existing template required for REPLACE")
	}
	out := *existing
	res := &Result{Service: composeService, Template: out}

	if svc.Image != "" {
		res.Updated = append(res.Updated, fmt.Sprintf("Repository → %s", svc.Image))
		out.Repository = svc.Image
	}

	for _, w := range adoptionWarnings(svc, existing, cfg) {
		res.Warnings = append(res.Warnings, w)
	}

	res.Template = out
	return res, nil
}

func adoptionWarnings(svc composetypes.ServiceConfig, existing *unraid.Template, cfg *config.File) []string {
	var warns []string
	if cfg.DockerSocket.Mode == "tcp_proxy" && cfg.DockerSocket.ProxyHost != "" {
		warns = append(warns, fmt.Sprintf("preserve DOCKER_HOST=%s (tcp proxy)", cfg.DockerSocket.ProxyHost))
	}
	if existing.Name != "" && existing.Name != svc.ContainerName {
		warns = append(warns, fmt.Sprintf("container name %q differs from compose container_name", existing.Name))
	}
	return warns
}
