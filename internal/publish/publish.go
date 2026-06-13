package publish

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

const remoteDir = "/boot/config/plugins/dockerMan/templates-user"

// SCP copies local template XML files to Unraid templates-user (optional v1 helper).
func SCP(host, localDir string, dryRun bool) error {
	if host == "" {
		return fmt.Errorf("host is required for publish")
	}
	entries, err := os.ReadDir(localDir)
	if err != nil {
		return fmt.Errorf("read output dir: %w", err)
	}
	var files []string
	for _, e := range entries {
		if !e.IsDir() && strings.HasSuffix(e.Name(), ".xml") {
			files = append(files, filepath.Join(localDir, e.Name()))
		}
	}
	if len(files) == 0 {
		return fmt.Errorf("no .xml files in %s", localDir)
	}
	for _, f := range files {
		dest := fmt.Sprintf("root@%s:%s/", host, remoteDir)
		if dryRun {
			fmt.Printf("would scp %s → %s\n", f, dest)
			continue
		}
		cmd := exec.Command("scp", f, dest)
		cmd.Stdout = os.Stdout
		cmd.Stderr = os.Stderr
		if err := cmd.Run(); err != nil {
			return fmt.Errorf("scp %s: %w", filepath.Base(f), err)
		}
		fmt.Printf("published %s\n", filepath.Base(f))
	}
	return nil
}
