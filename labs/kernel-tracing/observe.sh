#!/bin/sh
# 在既有的 IPv4 单跳实验拓扑上采集一次请求组。仅写本次创建的实例。
set -eu

case "${1-}" in
    local)   target=192.0.2.254; ttl=8; identifier=52074 ;;
    forward) target=198.51.100.2; ttl=8; identifier=52174 ;;
    ttl)     target=198.51.100.2; ttl=1; identifier=52274 ;;
    *) echo "用法：sh $0 local|forward|ttl" >&2; exit 2 ;;
esac

root=/sys/kernel/tracing
if ! grep -q " $root tracefs " /proc/mounts || [ ! -d "$root/instances" ]; then
    echo "请检查 tracefs 挂载点与实例支持。" >&2
    exit 1
fi
ip -n mln-router link show dev r0 >/dev/null
ip -n mln-router link show dev r1 >/dev/null
ip -n mln-left link show dev a0 >/dev/null
ip -n mln-right link show dev b0 >/dev/null

instance=$root/instances/mln-net-$$
cleanup_trace() {
    printf '0\n' > "$instance/tracing_on" || :
    if ! rmdir "$instance"; then
        echo "请核对残留实例 $instance" >&2
        exit 1
    fi
}
mkdir "$instance"
trap cleanup_trace EXIT
trap 'exit 1' HUP INT TERM
printf 'case=%s instance=%s target=%s ttl=%s echo_id=%s\n' \
    "$1" "$instance" "$target" "$ttl" "$identifier"
printf '0\n' > "$instance/tracing_on"
printf 'trace_clock='
cat "$instance/trace_clock"

for event in netif_receive_skb net_dev_queue net_dev_start_xmit net_dev_xmit; do
    directory=$instance/events/net/$event
    if ! grep -Eq 'field:.*[[:space:]]name;' "$directory/format"; then
        echo "事件 $event 缺失或没有 name 字段，停止采集。" >&2
        exit 1
    fi
    printf '%s\n' 'name == "r0" || name == "r1"' > "$directory/filter"
    printf '1\n' > "$directory/enable"
done

printf '1\n' > "$instance/tracing_on"
status=0
ip netns exec mln-left ping -4 -n -e "$identifier" -t "$ttl" -c 2 -W 1 "$target" ||
    status=$?
printf '0\n' > "$instance/tracing_on"
printf 'ping_exit=%s\n' "$status"
cat "$instance/trace"
for stats in "$instance"/per_cpu/cpu*/stats; do
    printf '%s\n' "$stats"
    grep -E 'overrun|dropped events' "$stats"
done
printf 'capture_complete=1\n'
exit "$status"
