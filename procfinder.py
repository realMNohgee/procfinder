#!/usr/bin/env python3
"""procfinder - Find processes by name, port, or PID.

Commands:
    find    Find processes by name, port, or PID
    list    List all processes
    kill    Kill processes by name, port, or PID
"""

import argparse
import json
import os
import signal
import subprocess
import sys


def common_args():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--format", choices=["text", "json"], default="text",
                        help="Output format (default: text)")
    return parser


SIGNAL_MAP = {
    "HUP": signal.SIGHUP,
    "INT": signal.SIGINT,
    "QUIT": signal.SIGQUIT,
    "KILL": signal.SIGKILL,
    "TERM": signal.SIGTERM,
    "STOP": signal.SIGSTOP,
    "CONT": signal.SIGCONT,
    "USR1": signal.SIGUSR1,
    "USR2": signal.SIGUSR2,
}


def parse_signal(sig_str):
    """Parse a signal name or number."""
    sig_str = sig_str.upper()
    if sig_str in SIGNAL_MAP:
        return SIGNAL_MAP[sig_str]
    if sig_str.startswith("SIG"):
        sig_str = sig_str[3:]
    if sig_str in SIGNAL_MAP:
        return SIGNAL_MAP[sig_str]
    try:
        return int(sig_str)
    except ValueError:
        return signal.SIGTERM


def run_ps():
    """Run 'ps aux' and parse output into list of dicts."""
    result = subprocess.run(
        ["ps", "aux"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        return []

    processes = []
    lines = result.stdout.strip().split("\n")
    if not lines:
        return []

    # Parse header to find column positions
    header = lines[0]
    # ps aux columns: USER PID %CPU %MEM VSZ RSS TT STAT STARTED TIME COMMAND
    for line in lines[1:]:
        parts = line.split(None, 10)  # Split into max 11 parts
        if len(parts) < 11:
            continue
        try:
            proc = {
                "user": parts[0],
                "pid": int(parts[1]),
                "cpu": float(parts[2]),
                "mem": float(parts[3]),
                "vsz": parts[4],
                "rss": parts[5],
                "tt": parts[6],
                "stat": parts[7],
                "started": parts[8],
                "time": parts[9],
                "command": parts[10],
            }
            processes.append(proc)
        except (ValueError, IndexError):
            continue
    return processes


def find_by_port(port):
    """Find process using a specific port via lsof."""
    result = subprocess.run(
        ["lsof", "-i", f"TCP:{port}", "-P", "-n"],
        capture_output=True, text=True
    )
    pids = set()
    for line in result.stdout.strip().split("\n")[1:]:
        parts = line.split()
        if len(parts) >= 2:
            try:
                pids.add(int(parts[1]))
            except ValueError:
                continue
    # Also try with UDP
    result_udp = subprocess.run(
        ["lsof", "-i", f"UDP:{port}", "-P", "-n"],
        capture_output=True, text=True
    )
    for line in result_udp.stdout.strip().split("\n")[1:]:
        parts = line.split()
        if len(parts) >= 2:
            try:
                pids.add(int(parts[1]))
            except ValueError:
                continue
    return sorted(pids)


def get_parent_pid(pid):
    """Get parent PID using ps."""
    result = subprocess.run(
        ["ps", "-p", str(pid), "-o", "ppid="],
        capture_output=True, text=True
    )
    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def get_uptime(pid):
    """Get process uptime using ps etime."""
    result = subprocess.run(
        ["ps", "-p", str(pid), "-o", "etime="],
        capture_output=True, text=True
    )
    etime = result.stdout.strip()
    if not etime:
        return None
    return etime


def format_process(proc, show_extra=False):
    """Format a single process for text output."""
    lines = [f"PID: {proc['pid']}  CPU: {proc['cpu']}%  MEM: {proc['mem']}%  CMD: {proc['command']}"]
    if show_extra and "ppid" in proc:
        lines.append(f"  PPID: {proc.get('ppid', '?')}  User: {proc['user']}  Stat: {proc['stat']}")
        if "uptime" in proc:
            lines.append(f"  Uptime: {proc['uptime']}")
    return "\n".join(lines)


def output_processes(procs, fmt, show_extra=False):
    """Output process list in text or json format."""
    if fmt == "json":
        print(json.dumps({"processes": procs}, indent=2))
    else:
        if not procs:
            print("No matching processes found.")
        for proc in procs:
            print(format_process(proc, show_extra))
            print()


def cmd_find(args):
    """Find processes by name, port, or PID."""
    all_procs = run_ps()
    results = []

    # Find by PID
    if args.pid:
        for proc in all_procs:
            if proc["pid"] == args.pid:
                proc["ppid"] = get_parent_pid(proc["pid"])
                proc["uptime"] = get_uptime(proc["pid"])
                results.append(proc)
                break

    # Find by name
    elif args.name:
        search = args.name.lower()
        for proc in all_procs:
            if search in proc["command"].lower() and proc["pid"] != os.getpid():
                proc["ppid"] = get_parent_pid(proc["pid"])
                proc["uptime"] = get_uptime(proc["pid"])
                results.append(proc)

    # Find by port
    elif args.port:
        pids = find_by_port(args.port)
        for proc in all_procs:
            if proc["pid"] in pids:
                proc["ppid"] = get_parent_pid(proc["pid"])
                proc["uptime"] = get_uptime(proc["pid"])
                results.append(proc)

    output_processes(results, args.format, show_extra=True)
    return 0 if results else 1


def cmd_list(args):
    """List all processes."""
    all_procs = run_ps()
    for proc in all_procs:
        proc["ppid"] = get_parent_pid(proc["pid"])
        proc["uptime"] = get_uptime(proc["pid"])

    output_processes(all_procs, args.format, show_extra=args.format == "text")
    return 0


def cmd_kill(args):
    """Kill processes by name, port, or PID."""
    sig = parse_signal(args.signal or "TERM")
    sig_name = args.signal or "TERM"

    targets = []

    if args.pid:
        targets.append(args.pid)
    elif args.name:
        all_procs = run_ps()
        search = args.name.lower()
        for proc in all_procs:
            if search in proc["command"].lower() and proc["pid"] != os.getpid():
                targets.append(proc["pid"])
    elif args.port:
        targets = [int(p) for p in find_by_port(args.port)]

    if not targets:
        print("No target processes found.", file=sys.stderr)
        return 1

    killed = []
    failed = []

    for pid in targets:
        try:
            os.kill(pid, sig)
            killed.append(pid)
        except (ProcessLookupError, PermissionError) as e:
            failed.append({"pid": pid, "error": str(e)})

    if args.format == "json":
        print(json.dumps({
            "signal": sig_name,
            "killed": killed,
            "failed": failed
        }))
    else:
        for pid in killed:
            print(f"Sent {sig_name} to PID {pid}")
        for item in failed:
            print(f"Failed to kill PID {item['pid']}: {item['error']}", file=sys.stderr)

    return 0 if killed else 1


def main():
    parser = argparse.ArgumentParser(
        description="procfinder - Find processes by name, port, or PID",
        parents=[common_args()]
    )
    sub = parser.add_subparsers(dest="command", help="Commands")

    # find
    p_find = sub.add_parser("find", help="Find processes", parents=[common_args()])
    find_group = p_find.add_mutually_exclusive_group(required=True)
    find_group.add_argument("--name", "-n", help="Search by process name")
    find_group.add_argument("--port", "-p", type=int, help="Search by port number")
    find_group.add_argument("--pid", type=int, help="Search by PID")

    # list
    p_list = sub.add_parser("list", help="List all processes", parents=[common_args()])

    # kill
    p_kill = sub.add_parser("kill", help="Kill processes", parents=[common_args()])
    kill_group = p_kill.add_mutually_exclusive_group(required=True)
    kill_group.add_argument("--name", "-n", help="Kill by process name")
    kill_group.add_argument("--port", "-p", type=int, help="Kill by port number")
    kill_group.add_argument("--pid", type=int, help="Kill by PID")
    p_kill.add_argument("--signal", "-s", default="TERM",
                        help="Signal to send (default: TERM)")

    args = parser.parse_args()

    if args.command == "find":
        return cmd_find(args)
    elif args.command == "list":
        return cmd_list(args)
    elif args.command == "kill":
        return cmd_kill(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
