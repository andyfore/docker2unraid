package cli

import (
	"fmt"
	"os"
	"path/filepath"

	"github.com/spf13/cobra"

	"github.com/andyfore/docker2unraid/internal/adopt"
	"github.com/andyfore/docker2unraid/internal/compose"
	"github.com/andyfore/docker2unraid/internal/config"
	"github.com/andyfore/docker2unraid/internal/inventory"
	"github.com/andyfore/docker2unraid/internal/reconcile"
	"github.com/andyfore/docker2unraid/internal/report"
	"github.com/andyfore/docker2unraid/internal/unraid"
)

var convertOut string

var convertCmd = &cobra.Command{
	Use:   "convert [compose-file]",
	Short: "Generate merged Unraid template XML for CREATE/REPLACE services",
	Args:  cobra.ExactArgs(1),
	RunE: func(cmd *cobra.Command, args []string) error {
		cfg, err := config.Load(GlobalConfig)
		if err != nil {
			return exitErr(err)
		}
		project, err := compose.Load(args[0])
		if err != nil {
			return exitErr(err)
		}
		var containers []inventory.Container
		if GlobalHost != "" {
			containers, err = inventory.FromSSH(GlobalHost)
			if err != nil {
				return exitErr(err)
			}
		}
		plan := reconcile.Build(project, cfg, containers)
		plan.Host = GlobalHost
		report.PrintPlan(os.Stdout, plan)

		if err := os.MkdirAll(convertOut, 0o755); err != nil {
			return exitErr(err)
		}

		var results []adopt.Result
		for _, sp := range plan.Services {
			switch sp.Action {
			case reconcile.ActionSkip, reconcile.ActionReview:
				continue
			}
			svc := project.Services[sp.ComposeService]
			var existing *unraid.Template
			if sp.MatchName != "" {
				local := filepath.Join("testdata", "fixtures", unraid.TemplateFilename(sp.MatchName))
				if _, err := os.Stat(local); err == nil {
					existing, _ = unraid.LoadTemplate(local)
				}
			}
			if sp.Action == reconcile.ActionReplace && existing != nil {
				res, err := adopt.MergeReplace(sp.ComposeService, svc, existing, cfg)
				if err != nil {
					return exitErr(err)
				}
				outPath := filepath.Join(convertOut, unraid.TemplateFilename(res.Template.Name))
				if err := res.Template.Write(outPath); err != nil {
					return exitErr(err)
				}
				fmt.Printf("wrote %s\n", outPath)
				results = append(results, *res)
				continue
			}
			name := sp.ComposeService
			if svc.ContainerName != "" {
				name = svc.ContainerName
			}
			t := unraid.Template{
				Version:    "2",
				Name:       name,
				Repository: svc.Image,
				Network:    "bridge",
				Shell:      "sh",
			}
			outPath := filepath.Join(convertOut, unraid.TemplateFilename(name))
			if err := t.Write(outPath); err != nil {
				return exitErr(err)
			}
			fmt.Printf("wrote %s (baseline stub)\n", outPath)
		}

		report.PrintAdoption(os.Stdout, results)
		report.PrintChecklist(os.Stdout, plan)
		return nil
	},
}

func init() {
	convertCmd.Flags().StringVarP(&convertOut, "output", "o", "./out", "Output directory for XML templates")
	rootCmd.AddCommand(convertCmd)
}
