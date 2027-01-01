# Bash interactive hook lifecycle.

# @implements s-d9v4ny
# @implements s-w7r2vn
# @implements s-h3f6wb
# @tested-by #ut-b6y8gc
# #im-e8b6d9ef
_tuicolors_bash_event() {
    "$_tuicolors_bash_bin" _shell-event bash "$$" "$@" >/dev/null 2>&1 || :
}

_tuicolors_bash_before() {
    local code=$2
    case $1 in
        _tuicolors_bash_*) return "$code" ;;
    esac
    if [[ $_tuicolors_bash_armed == 1 ]]; then
        _tuicolors_bash_armed=0
        _tuicolors_bash_event before "$1"
    fi
    return "$code"
}

_tuicolors_bash_after() {
    local code=$1
    _tuicolors_bash_armed=0
    _tuicolors_bash_event after "$code"
    return "$code"
}

_tuicolors_bash_arm() {
    _tuicolors_bash_armed=1
}

_tuicolors_bash_exit() {
    local code=$1
    _tuicolors_bash_armed=0
    _tuicolors_bash_event exit
    return "$code"
}

_tuicolors_bash_decode_debug() { _tuicolors_bash_previous_debug=$1; }
_tuicolors_bash_decode_exit() { _tuicolors_bash_previous_exit=$1; }

[[ $- == *i* && -z ${_tuicolors_bash_bin-} && -n ${1-} ]] || return 0
"$1" _supports_terminal >/dev/null 2>&1 || return 0
_tuicolors_bash_bin=$1
_tuicolors_bash_armed=0

_tuicolors_bash_previous_debug=${2-}
_tuicolors_bash_previous_exit=${3-}
if [[ -n $_tuicolors_bash_previous_debug ]]; then
    eval "_tuicolors_bash_decode_debug ${_tuicolors_bash_previous_debug#trap -- }"
fi
if [[ -n $_tuicolors_bash_previous_exit ]]; then
    eval "_tuicolors_bash_decode_exit ${_tuicolors_bash_previous_exit#trap -- }"
fi

if { (( BASH_VERSINFO[0] > 5 )) ||
     (( BASH_VERSINFO[0] == 5 && BASH_VERSINFO[1] >= 1 )); } &&
   [[ $(declare -p PROMPT_COMMAND 2>/dev/null) == 'declare -a '* ]]; then
    PROMPT_COMMAND=('_tuicolors_bash_after "$?"' "${PROMPT_COMMAND[@]}" '_tuicolors_bash_arm')
else
    PROMPT_COMMAND=$'_tuicolors_bash_after "$?"\n'"${PROMPT_COMMAND-}"$'\n_tuicolors_bash_arm'
fi
_tuicolors_bash_event start
"$_tuicolors_bash_bin" run >/dev/null
trap '_tuicolors_bash_exit "$?"; '"${_tuicolors_bash_previous_exit:-:}" EXIT
if [[ -n $_tuicolors_bash_previous_debug ]]; then
    _tuicolors_bash_debug_trap='_tuicolors_bash_before "$BASH_COMMAND" "$?"; '"$_tuicolors_bash_previous_debug"
else
    _tuicolors_bash_debug_trap='_tuicolors_bash_before "$BASH_COMMAND" 0'
fi
