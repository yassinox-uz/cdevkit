"""Tab completion for cdk: `cdk completion bash|zsh|powershell` prints a script to load
from the shell's start-up file. No Qt, no files written: the user decides where it goes.

The first word completes to a command or a source file (cdk bv runs bfs_v2.cpp, so a file
is a valid first word); later words complete to C, C++ and D files and folders."""

from __future__ import annotations

from . import languages

SHELLS = ("bash", "zsh", "powershell")
# Without .c++: a + means something else in the zsh and bash patterns below.
SOURCE_EXTENSIONS = tuple(e[1:] for e in languages.SOURCE_EXTENSIONS if "+" not in e) + ("h", "hpp")

LOAD_HINT = {
    "bash": 'eval "$(cdk completion bash)"            # in ~/.bashrc',
    "zsh": 'eval "$(cdk completion zsh)"             # in ~/.zshrc, after compinit',
    "powershell": "cdk completion powershell | Out-String | Invoke-Expression   # in $PROFILE",
}


def _bash(commands: dict[str, str]) -> str:
    names = " ".join(commands)
    patterns = "|".join(f"*.{e}" for e in SOURCE_EXTENSIONS)
    return f"""# cdk tab completion for bash. Load it with:  {LOAD_HINT['bash']}
_cdk_complete() {{
    local cur="${{COMP_WORDS[COMP_CWORD]}}"
    COMPREPLY=()
    if [ "$COMP_CWORD" -eq 1 ]; then
        COMPREPLY=( $(compgen -W "{names}" -- "$cur") )
    fi
    local f IFS=$'\n'                      # one file name per line: names may hold spaces
    for f in $(compgen -f -- "$cur"); do
        case "$f" in {patterns}) COMPREPLY+=( "$f" ) ;; *) [ -d "$f" ] && COMPREPLY+=( "$f" ) ;; esac
    done
}}
complete -o filenames -F _cdk_complete cdk        # bash escapes spaces and adds / after folders
"""


def _zsh(commands: dict[str, str]) -> str:
    described = "\n".join(f"        '{name}:{help_.replace(chr(39), '')}'" for name, help_ in commands.items())
    exts = "|".join(SOURCE_EXTENSIONS)
    return f"""# cdk tab completion for zsh. Load it with:  {LOAD_HINT['zsh']}
_cdk() {{
    if (( CURRENT == 2 )); then
        local -a cmds
        cmds=(
{described}
        )
        _describe 'command' cmds
    fi
    _files -g '*.({exts})'
}}
compdef _cdk cdk
"""


def _powershell(commands: dict[str, str]) -> str:
    rows = ",\n".join(f"        @('{name}', '{help_.replace(chr(39), chr(39) * 2)}')"
                      for name, help_ in commands.items())
    exts = ", ".join(f"'.{e}'" for e in SOURCE_EXTENSIONS)
    return f"""# cdk tab completion for PowerShell. Load it with:  {LOAD_HINT['powershell']}
Register-ArgumentCompleter -Native -CommandName cdk, cdk.cmd -ScriptBlock {{
    param($wordToComplete, $commandAst, $cursorPosition)
    $commands = @(
{rows}
    )
    $words = @($commandAst.CommandElements)
    $first = $words.Count -le 1 -or ($words.Count -eq 2 -and $wordToComplete)
    if ($first) {{
        foreach ($c in $commands) {{
            if ($c[0] -like "$wordToComplete*") {{
                [System.Management.Automation.CompletionResult]::new($c[0], $c[0], 'ParameterValue', $c[1])
            }}
        }}
    }}
    $extensions = @({exts})
    Get-ChildItem -Path "$wordToComplete*" -ErrorAction SilentlyContinue |
        Where-Object {{ $_.PSIsContainer -or $extensions -contains $_.Extension.ToLower() }} |
        ForEach-Object {{
            $name = Resolve-Path -Relative -LiteralPath $_.FullName
            # Resolve-Path puts a dot and a slash in front (a backslash on Windows): drop them unless typed
            if (-not $wordToComplete.StartsWith('.')) {{ $name = $name -replace '^\\.[\\\\/]', '' }}
            if ($_.PSIsContainer) {{ $name += [System.IO.Path]::DirectorySeparatorChar }}
            $text = if ($name -match '\\s') {{ "'$name'" }} else {{ $name }}
            [System.Management.Automation.CompletionResult]::new($text, $_.Name, 'ProviderItem', $_.FullName)
        }}
}}
"""


def script(shell: str, commands: dict[str, str]) -> str:
    """The completion script for `shell`; `commands` maps each command name to its help line."""
    return {"bash": _bash, "zsh": _zsh, "powershell": _powershell}[shell](commands)
