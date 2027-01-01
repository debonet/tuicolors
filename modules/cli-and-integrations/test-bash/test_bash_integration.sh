#!/usr/bin/env bash
# @spec modules/cli-and-integrations/specs/cli-and-integrations.md
# @proves s-d9v4ny
# @proves s-w7r2vn
# @proves s-h3f6wb
set -e # {#ut-b6y8gc}

if [[ ${1-} == --callbacks ]]; then
    events=()
    fixture() {
        case "$1" in
            _supports_terminal) return 0 ;;
            run) events+=("run") ;;
            _shell-event) events+=("$4:${5-}") ;;
        esac
    }
    source "$TUICOLORS_BASH_SCRIPT" fixture
    [[ ${#events[@]} == 0 ]]
    _tuicolors_bash_bin=fixture
    _tuicolors_bash_arm
    _tuicolors_bash_before "/usr/bin/true" 0
    _tuicolors_bash_after 0
    _tuicolors_bash_arm
    _tuicolors_bash_before "/usr/bin/false" 0
    _tuicolors_bash_after 1 || [[ $? == 1 ]]
    _tuicolors_bash_before _tuicolors_bash_arm 0
    _tuicolors_bash_exit 0
    [[ ${events[*]} == 'before:/usr/bin/true after:0 before:/usr/bin/false after:1 exit:' ]]
    exit
fi

export TUICOLORS_BASH_SCRIPT="$(pwd)/../src/tuicolors_apps/bash/setup.bash"
system_bash=/bin/bash
available_bash=$(command -v bash)
bash_executables=("$available_bash")
if [[ -x $system_bash && ! $available_bash -ef $system_bash ]]; then
    bash_executables+=("$system_bash")
fi

for executable in "${bash_executables[@]}"; do
    "$executable" --noprofile --norc -x "$0" --callbacks
    "$executable" --noprofile --norc -ix <<'BASH'
set +e
events=()
fixture() {
    case "$1" in
        _supports_terminal) return 0 ;;
        run) events+=("run") ;;
        _shell-event) events+=("$4:${5-}") ;;
    esac
}

trap 'previous_debug=ran' DEBUG
trap '[[ $exit_seen == ran ]] || exit 92' EXIT
declare -a PROMPT_COMMAND
PROMPT_COMMAND=('if [[ $? == 1 ]]; then previous_false_status=ran; fi' 'previous_array_tail=ran')
source "$TUICOLORS_BASH_SCRIPT" fixture "$(trap -p DEBUG)" "$(trap -p EXIT)"
trap "$_tuicolors_bash_debug_trap" DEBUG
/usr/bin/true
/usr/bin/false
[[ ${events[*]} == *'start: run'* ]] || exit 93
[[ ${events[*]} == *'before:/usr/bin/true after:0'* ]] || exit 94
[[ ${events[*]} == *'before:/usr/bin/false after:1'* ]] || exit 95
[[ $previous_false_status == ran && $previous_debug == ran ]] || exit 96
if (( BASH_VERSINFO[0] > 5 ||
      (BASH_VERSINFO[0] == 5 && BASH_VERSINFO[1] >= 1) )); then
    [[ $previous_array_tail == ran ]] || exit 100
else
    [[ ! ${previous_array_tail+x} ]] || exit 101
fi
exit_seen=ran
exit
BASH

    "$executable" --noprofile --norc -ix <<'BASH'
set +e
unsupported() { return 1; }
source "$TUICOLORS_BASH_SCRIPT" unsupported
[[ ! ${_tuicolors_bash_bin+x} ]] || exit 97
events=()
fixture() {
    case "$1" in
        _supports_terminal) return 0 ;;
        run) events+=("run") ;;
        _shell-event) events+=("$4:${5-}") ;;
    esac
}
PROMPT_COMMAND='if [[ $? == 1 ]]; then previous_false_status=ran; fi'
source "$TUICOLORS_BASH_SCRIPT" fixture
trap "$_tuicolors_bash_debug_trap" DEBUG
/usr/bin/false
[[ ${events[*]} == *'before:/usr/bin/false after:1'* ]] || exit 98
[[ $previous_false_status == ran ]] || exit 99
exit
BASH
done
