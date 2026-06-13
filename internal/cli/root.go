package cli

import (
	"fmt"
	"os"

	"github.com/spf13/cobra"
)

var (
	GlobalHost   string
	GlobalConfig string
)

var rootCmd = &cobra.Command{
	Use:   "docker2unraid",
	Short: "Convert docker-compose stacks to Unraid Docker templates",
	Long: `docker2unraid reconciles docker-compose.yml against existing Unraid containers,
adopts values from current templates on REPLACE, and emits merged XML for manual Apply
in the Unraid Docker tab (v1).`,
}

func Execute() error {
	return rootCmd.Execute()
}

func init() {
	rootCmd.PersistentFlags().StringVar(&GlobalHost, "host", "", "Unraid host (e.g. 10.0.40.10); inventory and publish")
	rootCmd.PersistentFlags().StringVar(&GlobalConfig, "config", "", "Path to docker2unraid.yaml (optional)")
}

func exitErr(err error) error {
	fmt.Fprintln(os.Stderr, "error:", err)
	return err
}
