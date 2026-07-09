# procfinder

Find processes by name, port, or PID. Show CPU%, memory, uptime, and parent PID. Kill signal support. Zero dependencies — uses `ps` and `lsof` via subprocess.

[hermtica.com/marketplace](https://hermtica.com/marketplace)

## Usage

### Find processes by name

```bash
python procfinder.py find --name python
python procfinder.py find --name nginx --format json
```

### Find by PID

```bash
python procfinder.py find --pid 1234
```

### Find by port

```bash
python procfinder.py find --port 8080
```

### List all processes

```bash
python procfinder.py list [--format json]
```

### Kill processes

```bash
python procfinder.py kill --name myapp
python procfinder.py kill --pid 1234 --signal KILL
python procfinder.py kill --port 3000 --signal TERM
```

## Options

| Flag | Description |
|------|-------------|
| `--format text\|json` | Output format (default: text) |
| `--name, -n` | Process name to search (find/kill) |
| `--port, -p` | Port number to search (find/kill) |
| `--pid` | Process ID (find/kill) |
| `--signal, -s` | Signal to send (default: TERM) |

## Supported Signals

HUP, INT, QUIT, KILL, TERM, STOP, CONT, USR1, USR2
