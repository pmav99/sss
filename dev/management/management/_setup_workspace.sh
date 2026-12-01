#!/usr/bin/env bash
set -euo pipefail

# Create a fresh workspace with the base and role instructions in AGENTS.md.
name="${1:?Usage: mgmt workspace create <name> <role> [revision]}"
role="${2:?Usage: mgmt workspace create <name> <role> [revision]}"
revision="${3:-@-}"

if [[ ! "$name" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]; then
  echo "Invalid workspace name: $name" >&2
  exit 1
fi
if [[ ! "$role" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]; then
  echo "Invalid agent role: $role" >&2
  exit 1
fi

root="$(jj workspace root)"
dest="$root/workspaces/$name"

# In a secondary workspace, .jj/repo is a file.
if [[ ! -d "$root/.jj/repo" ]]; then
  echo "Create workspaces from the main workspace" >&2
  exit 1
fi
if [[ -L "$root/workspaces" || -e "$dest" || -L "$dest" ]]; then
  echo "Cannot create workspace at: $dest" >&2
  exit 1
fi

base_file="$root/.agents/roles/base.md"
role_file="$root/.agents/roles/$role.md"
if [[ ! -f "$role_file" ]]; then
  echo "Unknown agent role: $role" >&2
  exit 1
fi
if [[ ! -f "$base_file" ]]; then
  echo "Missing base instructions: $base_file" >&2
  exit 1
fi

cd "$root"
mkdir -p workspaces
jj workspace add --name="$name" --revision="$revision" "$dest"

cd "$dest"
# AGENTS.md is ignored in this repository. Do not overwrite a file from another revision.
if [[ -e AGENTS.md || -L AGENTS.md ]]; then
  echo "Workspace already contains AGENTS.md: $dest" >&2
  exit 1
fi
pixi install --locked
set -C
cat "$base_file" "$role_file" > AGENTS.md
direnv allow .

echo "Workspace ready: $dest"
