# Guard against non-interactive shells (prevents app-shells/bash[pgo] sandbox violation #967645)
[[ $- != *i* ]] && return

case ${TERM} in
    dumb|unknown) return ;;
esac

case ${TERM} in
    [aEkx]term*|rxvt*|gnome*|konsole*|alacritty*|foot*|tmux*|screen*)
        PROMPT_COMMAND=('printf "\033]0;kensan | %s@%s:%s\007" "${USER}" "${HOSTNAME%%.*}" "${PWD/#$HOME/\~}"')
        ;;
esac

if [[ ${NO_COLOR} || ${TERM} == vt100 ]]; then
    if (( EUID == 0 )); then
        PS1='[kensan] \u@\h \w # '
    else
        PS1='[kensan] \u@\h \w $ '
    fi
elif (( EUID == 0 )); then
    PS1='\[\033[01;31m\][kensan]\[\033[00m\] \u@\h \[\033[01;34m\]\w #\[\033[00m\] '
else
    PS1='\[\033[01;36m\][kensan]\[\033[00m\] \u@\h \[\033[01;34m\]\w $\[\033[00m\] '
fi
