case ${TERM} in
    dumb|unknown) return ;;
esac

case ${TERM} in
    [aEkx]term*|rxvt*|gnome*|konsole*|alacritty*|foot*|tmux*|screen*)
        PROMPT_COMMAND='printf "\033]0;kensan | %s@%s:%s\007" "${USER}" "${HOSTNAME%%.*}" "${PWD/#$HOME/\~}"'
        ;;
esac

if [ "$(id -u)" -eq 0 ]; then
    PS1='\[\033[01;31m\][kensan]\[\033[00m\] \u@\h \[\033[01;34m\]\w #\[\033[00m\] '
else
    PS1='\[\033[01;32m\][kensan]\[\033[00m\] \u@\h \[\033[01;34m\]\w $\[\033[00m\] '
fi
