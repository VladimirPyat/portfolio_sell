# cursor-effort: terminal activity log for the estimate-effort skill.
# Paste into ~/.bashrc (interactive bash >= 4.4), then open a new terminal.
# One line per command start (s) and per prompt (p): epoch<TAB>event<TAB>cwd.
# Command text is never recorded. Monthly files stay small (~1 MB/month at heavy use).
CE_LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/cursor-effort"
CE_LOG_ROOTS="/work/"   # space-separated cwd prefixes to log; empty = log everywhere
__ce_log() {
  if [[ -n $CE_LOG_ROOTS ]]; then
    local r ok=
    for r in $CE_LOG_ROOTS; do [[ $PWD == "$r"* ]] && { ok=1; break; }; done
    [[ -n $ok ]] || return 0
  fi
  local f
  printf -v f '%s/activity-%(%Y-%m)T.tsv' "$CE_LOG_DIR" -1
  [[ -f $f ]] || { mkdir -p -m 700 "$CE_LOG_DIR"; : > "$f"; chmod 600 "$f"; }
  printf '%(%s)T\t%s\t%s\n' -1 "$1" "$PWD" >> "$f"
}
[[ $PS0 == *__ce_log* ]] || PS0='$(__ce_log s)'"${PS0}"
[[ $PROMPT_COMMAND == *__ce_log* ]] || PROMPT_COMMAND="__ce_log p${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
