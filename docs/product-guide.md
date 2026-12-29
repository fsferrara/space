# Space

Space is a tool to organize git worktrees into isolated folders called spaces.
The idea is to define a structured way to manage git worktrees that is agent agnostic so that different coding agents can share and operate within the same workspace structure seamlessly.

The `space` command has the following subcommands:

```text
usage: space [-h] <subcommand> ...

Workspace space manager.

Subcommands:
    create              create an empty space
    delete              tear a space down: remove its worktrees, then the space directory
    list                list all spaces under the spaces root
    worktree-add        add a repository worktree to an existing space
    worktree-remove     remove a repository worktree from an existing space
    worktree-clean      detach clean parked worktrees from an existing space
    worktree-list       list all worktrees in an existing space
    version             print the CLI version

options:
  -h, --help            show this help message and exit
```

## Space Root

All the spaces folders are created under the $SPACES_ROOT folder. When $SPACES_ROOT is not set, it defaults to `~/workspace/spaces`. The `--spaces-root` option can be used to override this location for individual commands.

## Pre-requirements

It requires `git` to be installed since `space` execute git commands at its core.

## Subcommands

To get help with a specific subcommand, use:

```text
space <subcommand> -h
```

All subcommands share the following set of options:

```text
  --spaces-root SPACES_ROOT spaces root directory (default: $SPACES_ROOT)
```

### Space Create

Create a new space.

```text
usage: space create [-h] SPACE

options:
  -h, --help            show this help message and exit
```

It creates a new space directory under the spaces root. For example, a `space create my-space` will create the directory `$SPACES_ROOT/my-space`.
The SPACE name should be alphanumeric plus hyphens/underscores, no whitespace or path separators:
`^[A-Za-z0-9][A-Za-z0-9_-]*$`.
The space directory contains a `space.yaml` metadata file describing the space description and slug, for example:

```yaml
space: my-space
```

The `space.yaml` file is an indicator that the directory is a managed space. The `space.yaml` file doesn't have a pre-defined schema and can contain arbitrary metadata about the space.

### Space List

List all spaces under the spaces root.

```text
usage: space list [-h]

options:
  -h, --help            show this help message and exit
```

It lists every direct child directory of the spaces root as a space, labeling each as managed (contains a `space.yaml` file) or unmanaged (does not). Files and hidden directories (names starting with `.`) are ignored.

### Space Worktree-Add

Add a repository worktree to an existing space.

```text
usage: space worktree-add [-h] --source-repo SOURCE_REPO [--name NAME] SPACE

options:
  -h, --help            show this help message and exit
  --source-repo SOURCE_REPO
                        path to the source repository
  --name NAME           checkout directory name (default: source repo basename)
```

The new worktree will be parked in a detached state, pointing to the latest commit of the default repository branch.

It requires a pre-existing SPACE to add the worktree to. The worktree will be added as first-level subdirectory under the space directory. For example: `$SPACES_ROOT/my-space/my-worktree`.

The SOURCE_REPO should be a filesystem path to an existing Git repository.

### Space Worktree-Clean

Tidy up an existing worktree.

```text
usage: space worktree-clean [-h] --worktree WORKTREE [--prune-branches] SPACE

options:
  -h, --help            show this help message and exit
  --worktree WORKTREE
                        path to the worktree to clean
  --prune-branches
                        prune branches after verifying every commit is in the base
```

This command do not remove the worktree. It only clean it up as it was freshly created.
Specifically, it check there are no uncommitted changes: if yes, it will abort the cleanup.
If no uncommitted changes are found, it will proceed with the cleanup.
Optionally, it will prune branches after verifying that every commit is in the base.
At the end, the worktree will be left in a detached state, pointing to the latest commit of the default repository branch.

### Space Worktree-Remove

Remove a repository worktree from an existing space.

```text
usage: space worktree-remove [-h] --worktree WORKTREE SPACE

options:
  -h, --help            show this help message and exit
  --worktree WORKTREE
                        path to the worktree to remove
```

It runs `git worktree remove` to delete the worktree and clean up git's metadata. The worktree directory is removed, and git's internal tracking of the worktree is cleaned up.

### Space Worktree-List

List all worktrees in an existing space.

```text
usage: space worktree-list [-h] SPACE

options:
  -h, --help            show this help message and exit
```

It lists each worktree directory under the space, showing its branch and commit info. For example: `my-worktree -> main @ abc123`.

### Space Delete

Safely delete a space.

```text
usage: space delete [-h] [--force] SPACE


options:
  -h, --help            show this help message and exit
  --force               discard dirty work and unique detached commits
```


A space has in it the `space.yaml`, the worktrees folders (as first-level subdirectories), and
other free-form folders/documents that are not part of any worktree.

For example: 

```
$SPACES_ROOT/my-space/
├── space.yaml
├── my-worktree/
├── free-form-file.txt
└── free-form-folder/
 └── free-form-file-in-folder.txt
```

Upon a delete request, there is a gatekeeping process to ensure that important data is not lost inadvertently. Precisely, the process will check for dirty worktrees and unique detached commits before proceeding with the deletion. In case any are found, the deletion will be aborted unless the `--force` flag is provided.

When a space is deleted
- the `space.yaml` will be deleted
- the workstrees will be deleted
- the free-form folders and files will be deleted

### Space Version

Print the CLI version.

```text
usage: space version [-h]

options:
  -h, --help            show this help message and exit
```

It prints the version of the `space` CLI, read from the package metadata.
