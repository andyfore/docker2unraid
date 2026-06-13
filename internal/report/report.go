package report

import (
	"encoding/json"
	"fmt"
	"io"
	"strings"

	"github.com/andyfore/docker2unraid/internal/adopt"
	"github.com/andyfore/docker2unraid/internal/reconcile"
)

func PrintPlan(w io.Writer, plan *reconcile.Plan) {
	fmt.Fprintf(w, "Host: %s\n\n", plan.Host)
	for _, s := range plan.Services {
		fmt.Fprintf(w, "%-8s %-16s", s.Action, s.ComposeService)
		if s.MatchName != "" {
			fmt.Fprintf(w, " → %s", s.MatchName)
		}
		if s.Reason != "" {
			fmt.Fprintf(w, " (%s)", s.Reason)
		}
		fmt.Fprintln(w)
		for _, warn := range s.Warnings {
			fmt.Fprintf(w, "         ! %s\n", warn)
		}
	}
}

func PrintPlanJSON(w io.Writer, plan *reconcile.Plan) error {
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	return enc.Encode(plan)
}

func PrintChecklist(w io.Writer, plan *reconcile.Plan) {
	fmt.Fprintln(w, "\nManual Apply checklist (v1):")
	fmt.Fprintln(w, "  1. Review plan output and back up appdata for REPLACE services")
	fmt.Fprintln(w, "  2. Copy generated XML to /boot/config/plugins/dockerMan/templates-user/ on Unraid")
	fmt.Fprintln(w, "  3. Docker tab → stop REPLACE containers (leave SKIP services running)")
	fmt.Fprintln(w, "  4. Edit each container → Apply (or Add Container from template)")
	fmt.Fprintln(w, "  5. Verify health and logs")
	var replace []string
	for _, s := range plan.Services {
		if s.Action == reconcile.ActionReplace {
			replace = append(replace, s.MatchName)
		}
	}
	if len(replace) > 0 {
		fmt.Fprintf(w, "  Stop before Apply: %s\n", strings.Join(replace, ", "))
	}
}

func PrintAdoption(w io.Writer, results []adopt.Result) {
	for _, r := range results {
		fmt.Fprintf(w, "\n=== %s ===\n", r.Service)
		for _, line := range r.Adopted {
			fmt.Fprintf(w, "  ADOPT  %s\n", line)
		}
		for _, line := range r.Updated {
			fmt.Fprintf(w, "  UPDATE %s\n", line)
		}
		for _, line := range r.Added {
			fmt.Fprintf(w, "  ADD    %s\n", line)
		}
		for _, line := range r.Warnings {
			fmt.Fprintf(w, "  WARN   %s\n", line)
		}
	}
}
