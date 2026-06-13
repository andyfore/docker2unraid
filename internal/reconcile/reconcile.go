package reconcile

import (
	"strings"

	composetypes "github.com/compose-spec/compose-go/v2/types"

	"github.com/andyfore/docker2unraid/internal/config"
	"github.com/andyfore/docker2unraid/internal/inventory"
)

type Action string

const (
	ActionSkip    Action = "SKIP"
	ActionCreate  Action = "CREATE"
	ActionReplace Action = "REPLACE"
	ActionReview  Action = "REVIEW"
)

type ServicePlan struct {
	ComposeService string `json:"compose_service"`
	Action         Action `json:"action"`
	MatchName      string `json:"match_name,omitempty"`
	MatchImage     string `json:"match_image,omitempty"`
	Reason         string `json:"reason,omitempty"`
	Warnings       []string `json:"warnings,omitempty"`
}

type Plan struct {
	Host     string        `json:"host"`
	Services []ServicePlan `json:"services"`
}

func Build(project *composetypes.Project, cfg *config.File, containers []inventory.Container) *Plan {
	plan := &Plan{Services: make([]ServicePlan, 0, len(project.Services))}
	skipSet := toSet(cfg.Skip)
	onlySet := toSet(cfg.Only)

	for name, svc := range project.Services {
		if len(onlySet) > 0 && !onlySet[name] {
			continue
		}
		sp := ServicePlan{ComposeService: name}

		if skipSet[name] {
			sp.Action = ActionSkip
			sp.Reason = "explicit skip in config"
			plan.Services = append(plan.Services, sp)
			continue
		}

		if ex, ok := cfg.Existing[name]; ok {
			sp.Action = ActionSkip
			sp.MatchName = ex.Match.Name
			sp.Reason = "marked existing in config"
			plan.Services = append(plan.Services, sp)
			continue
		}

		match := findMatch(name, svc.Image, containers)
		if match != nil {
			if rule := replaceRule(cfg, name, match.Name); rule != nil || isReplaceTarget(cfg, match.Name) {
				sp.Action = ActionReplace
				sp.MatchName = match.Name
				sp.MatchImage = match.Image
				sp.Reason = "matched running container; upgrade/replace"
			} else if isSharedInfra(name, svc.Image) {
				sp.Action = ActionSkip
				sp.MatchName = match.Name
				sp.Reason = "shared infrastructure already running"
			} else {
				sp.Action = ActionReview
				sp.MatchName = match.Name
				sp.Reason = "possible match — confirm skip or replace"
			}
			plan.Services = append(plan.Services, sp)
			continue
		}

		sp.Action = ActionCreate
		sp.Reason = "no matching container"
		plan.Services = append(plan.Services, sp)
	}

	return plan
}

func findMatch(serviceName, image string, containers []inventory.Container) *inventory.Container {
	imageRepo := strings.Split(image, ":")[0]
	for i := range containers {
		c := &containers[i]
		if strings.EqualFold(c.Name, serviceName) {
			return c
		}
	}
	for i := range containers {
		c := &containers[i]
		if strings.Contains(c.Image, imageRepo) {
			return c
		}
	}
	return nil
}

func isSharedInfra(name, image string) bool {
	lower := strings.ToLower(name + " " + image)
	return strings.Contains(lower, "postgres") || strings.Contains(lower, "redis") ||
		strings.Contains(lower, "mariadb") || strings.Contains(lower, "dockersocket") ||
		strings.Contains(lower, "socket-proxy")
}

func replaceRule(cfg *config.File, composeService, containerName string) *config.ReplaceRule {
	for i := range cfg.Replace {
		r := &cfg.Replace[i]
		if r.ComposeService == composeService || strings.EqualFold(r.MatchName, containerName) {
			return r
		}
	}
	return nil
}

func isReplaceTarget(cfg *config.File, containerName string) bool {
	for _, r := range cfg.Replace {
		if strings.EqualFold(r.MatchName, containerName) {
			return true
		}
	}
	return false
}

func toSet(items []string) map[string]bool {
	m := make(map[string]bool, len(items))
	for _, s := range items {
		m[s] = true
	}
	return m
}
