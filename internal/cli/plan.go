package cli

import (
	"os"

	"github.com/spf13/cobra"

	"github.com/andyfore/docker2unraid/internal/compose"
	"github.com/andyfore/docker2unraid/internal/config"
	"github.com/andyfore/docker2unraid/internal/inventory"
	"github.com/andyfore/docker2unraid/internal/reconcile"
	"github.com/andyfore/docker2unraid/internal/report"
)

var planJSON bool

var planCmd = &cobra.Command{
	Use:   "plan [compose-file]",
	Short: "Inventory Unraid and reconcile compose services (no XML written)",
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
		if planJSON {
			if err := report.PrintPlanJSON(os.Stdout, plan); err != nil {
				return exitErr(err)
			}
		} else {
			report.PrintPlan(os.Stdout, plan)
			report.PrintChecklist(os.Stdout, plan)
		}
		return nil
	},
}

func init() {
	planCmd.Flags().BoolVar(&planJSON, "json", false, "Emit plan as JSON")
	rootCmd.AddCommand(planCmd)
}
