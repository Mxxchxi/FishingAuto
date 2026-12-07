// AutoFish.exe reuses the release logic from AutoFish.bat without requiring Python.
package main

import (
	"bytes"
	_ "embed"
	"encoding/base64"
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"unicode/utf16"
)

//go:embed AutoFish.bat
var launcher []byte

func run() error {
	_, script, found := bytes.Cut(launcher, []byte("#__FA_PS__"))
	if !found {
		return errors.New("missing release launcher")
	}

	executable, err := os.Executable()
	if err != nil {
		return err
	}
	directory := filepath.Dir(executable)
	root := os.Getenv("SystemRoot")
	if root == "" {
		return errors.New("Windows system directory was not found")
	}
	powerShell := filepath.Join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	wrapped := "$ErrorActionPreference='Stop'; try {\n" + string(script) +
		"\n} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }"
	encoded := utf16.Encode([]rune(wrapped))
	buffer := make([]byte, len(encoded)*2)
	for index, value := range encoded {
		binary.LittleEndian.PutUint16(buffer[index*2:], value)
	}

	command := exec.Command(powerShell, "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.StdEncoding.EncodeToString(buffer))
	command.Stdin, command.Stdout, command.Stderr = os.Stdin, os.Stdout, os.Stderr
	command.Env = append(os.Environ(), "FA_ROLE=user", "FA_DESKTOP_ONLY=1", "FA_DESKTOP_DIR="+directory)
	key := filepath.Join(directory, "key.txt")
	if info, err := os.Stat(key); err == nil && info.Mode().IsRegular() {
		command.Env = append(command.Env, "FISHINGAUTO_KEY_FILE="+key)
	}
	return command.Run()
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		fmt.Fprintln(os.Stderr, "Press Enter to close.")
		fmt.Scanln()
		os.Exit(1)
	}
}
