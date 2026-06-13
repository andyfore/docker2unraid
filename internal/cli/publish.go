package cli

import (
	"github.com/spf13/cobra"

	"github.com/andyfore/docker2unraid/internal/publish"
)

var publishDryRun bool
var publishDir string

var publishCmd = &cobra.Command{
	Use:   "publish",
	Short: "SCP generated templates to Unraid templates-user (optional)",
	RunE: func(cmd *cobra.Command, args []string) error {
		if err := publish.SCP(GlobalHost, publishDir, publishDryRun); err != nil {
			return exitErr(err)
		}
		return nil
	},
}

func init() {
	publishCmd.Flags().StringVarP(&publishDir, "input", "i", "./out", "Local directory containing .xml templates")
	publishCmd.Flags().BoolVar(&publishDryRun, "dry-run", false, "Print scp commands without executing")
	rootCmd.AddCommand(publishCmd)
}
