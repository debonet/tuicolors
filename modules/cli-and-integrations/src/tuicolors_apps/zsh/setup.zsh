# Loaded by an interactive zsh startup file.
[[ -o interactive && -n $TTY ]] || return 0
[[ -z ${_tuicolors_bin-} ]] || return 0

typeset -g _tuicolors_bin=${1:-${commands[tuicolors]-}}
if [[ -z $_tuicolors_bin ]] || ! "$_tuicolors_bin" _supports_terminal >/dev/null 2>&1; then
  unset _tuicolors_bin
  return 0
fi
autoload -Uz add-zsh-hook
typeset -g _tuicolors_runtime=${XDG_RUNTIME_DIR:-$HOME/.cache}/tuicolors
command mkdir -p -m 700 -- "$_tuicolors_runtime" || return 0
typeset -g _tuicolors_context="$_tuicolors_runtime/${TTY:t}.context"
typeset -g _tuicolors_directory=$PWD
typeset -g _tuicolors_foreground=''
typeset -g _tuicolors_reason=''

_tuicolors_publish_context() {
  local temporary="$_tuicolors_context.$$"
  ( umask 077
    printf '%s\0' "$PWD" "$$" "$_tuicolors_foreground" > "$temporary"
  ) && command mv -f -- "$temporary" "$_tuicolors_context"
}

_tuicolors_write_state() {
  local phase=$1 reason=${_tuicolors_reason:-Working directory changed}
  if [[ $phase == error ]]; then
    reason="Exit code $2: $reason"
  fi
  if [[ -n $_tuicolors_foreground && $_tuicolors_foreground != ';' ]]; then
    phase+="-$_tuicolors_foreground"
  fi
  "$_tuicolors_bin" state --app zsh --session "$$" --pid "$$" -- "$phase" "$reason"
}

_tuicolors_preexec() {
  local word line=${3:-$1}
  _tuicolors_reason=${1:-$line}
  _tuicolors_reason=${_tuicolors_reason[1,120]}
  [[ -n ${_tuicolors_reason//[[:space:]]/} ]] || _tuicolors_reason='Shell command'
  _tuicolors_foreground=';'
  for word in ${(z)line}; do
    case $word in
      (';'|'&&'|'||'|'|'|'('|\{|command|exec|noglob|nocorrect|[[:alnum:]_]*=*) continue ;;
    esac
    word=${(Q)word}
    _tuicolors_foreground=${word:t}
    break
  done
  _tuicolors_write_state working
  _tuicolors_publish_context
}

_tuicolors_precmd() {
  local code=$?
  if [[ -n $_tuicolors_foreground ]]; then
    if (( code == 0 )); then
      _tuicolors_write_state completed
    else
      _tuicolors_write_state error "$code"
    fi
  fi
  _tuicolors_foreground=''
  _tuicolors_reason=''
  _tuicolors_publish_context
}

_tuicolors_chpwd() {
  local directory=$_tuicolors_directory
  _tuicolors_directory=$PWD
  if [[ -n $_tuicolors_foreground ]]; then
    _tuicolors_write_state working
  else
    _tuicolors_write_state completed
  fi
  _tuicolors_publish_context
  if [[ $directory != "$PWD" && -d $directory ]]; then
    (builtin cd -q -- "$directory" && "$_tuicolors_bin" state --app zsh --session "$$" --clear)
  fi
}

_tuicolors_exit() {
  "$_tuicolors_bin" state --app zsh --session "$$" --clear
}

_tuicolors_publish_context
"$_tuicolors_bin" run >/dev/null
add-zsh-hook preexec _tuicolors_preexec
add-zsh-hook precmd _tuicolors_precmd
add-zsh-hook chpwd _tuicolors_chpwd
add-zsh-hook zshexit _tuicolors_exit
