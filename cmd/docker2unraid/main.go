package main

import (
	"os"

	"github.com/andyfore/docker2unraid/internal/cli"
)

func main() {
	if err := cli.Execute(); err != nil {
		os.Exit(1)
	}
}
