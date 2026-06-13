package reconcile_test

import (
	"testing"

	composetypes "github.com/compose-spec/compose-go/v2/types"

	"github.com/andyfore/docker2unraid/internal/config"
	"github.com/andyfore/docker2unraid/internal/inventory"
	"github.com/andyfore/docker2unraid/internal/reconcile"
)

func TestBuildAuthentikPlan(t *testing.T) {
	cfg := &config.File{
		Skip: []string{"postgresql"},
		Replace: []config.ReplaceRule{
			{MatchName: "authentik", ComposeService: "server"},
			{MatchName: "authentik-worker", ComposeService: "worker"},
		},
	}
	project := &composetypes.Project{
		Services: composetypes.Services{
			"postgresql": {Name: "postgresql", Image: "postgres:16-alpine"},
			"server":     {Name: "server", Image: "ghcr.io/goauthentik/server:2026.5.3"},
			"worker":     {Name: "worker", Image: "ghcr.io/goauthentik/server:2026.5.3"},
		},
	}
	containers := []inventory.Container{
		{Name: "postgresql", Image: "postgres:17"},
		{Name: "authentik", Image: "ghcr.io/goauthentik/server"},
		{Name: "authentik-worker", Image: "ghcr.io/goauthentik/server:2025.8.1"},
	}
	plan := reconcile.Build(project, cfg, containers)
	actions := map[string]reconcile.Action{}
	for _, s := range plan.Services {
		actions[s.ComposeService] = s.Action
	}
	if actions["postgresql"] != reconcile.ActionSkip {
		t.Fatalf("postgresql: got %s", actions["postgresql"])
	}
	if actions["server"] != reconcile.ActionReplace {
		t.Fatalf("server: got %s", actions["server"])
	}
	if actions["worker"] != reconcile.ActionReplace {
		t.Fatalf("worker: got %s", actions["worker"])
	}
}
