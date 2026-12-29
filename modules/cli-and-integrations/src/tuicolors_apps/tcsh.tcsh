if ( ! $?prompt || $?_tuicolors_tcsh_bin || $#argv == 0 ) goto tuicolors_end
"$argv[1]" _supports_terminal >& /dev/null
if ( $status != 0 ) goto tuicolors_end
set _tuicolors_tcsh_bin = "$argv[1]"

set _tuicolors_tcsh_precmd = "`alias precmd`"
set _tuicolors_tcsh_postcmd = "`alias postcmd`"

"$_tuicolors_tcsh_bin" _shell-event tcsh $$ start >& /dev/null
"$_tuicolors_tcsh_bin" run > /dev/null

alias precmd '"$_tuicolors_tcsh_bin" _shell-event tcsh $$ after $status >& /dev/null; ' $_tuicolors_tcsh_precmd:q
alias postcmd '"$_tuicolors_tcsh_bin" _shell-event tcsh $$ before \!#:q >& /dev/null; ' $_tuicolors_tcsh_postcmd:q

tuicolors_end:
