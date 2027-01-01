status is-interactive; or return 0
set -q _tuicolors_fish_bin; and return 0
set -q argv[1]; or return 0
"$argv[1]" _supports_terminal >/dev/null 2>&1; or return 0
set -g _tuicolors_fish_bin "$argv[1]"

function _tuicolors_fish_before --on-event fish_preexec
    "$_tuicolors_fish_bin" _shell-event fish $fish_pid before "$argv[1]" >/dev/null 2>&1
end

function _tuicolors_fish_after --on-event fish_postexec
    set -l code $status
    "$_tuicolors_fish_bin" _shell-event fish $fish_pid after "$code" >/dev/null 2>&1
end

function _tuicolors_fish_exit --on-event fish_exit
    "$_tuicolors_fish_bin" _shell-event fish $fish_pid exit >/dev/null 2>&1
end

"$_tuicolors_fish_bin" _shell-event fish $fish_pid start >/dev/null 2>&1
"$_tuicolors_fish_bin" run >/dev/null
