#!/usr/bin/env python3
"""View and manage error logs."""
import sys
from pathlib import Path
from datetime import datetime
import json
import argparse


def list_errors(log_dir: Path) -> None:
    """List all error log files."""
    if not log_dir.exists():
        print(f"No error logs found. Directory doesn't exist: {log_dir}")
        return
    
    txt_files = sorted(log_dir.glob("error_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    json_files = sorted(log_dir.glob("error_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    
    if not txt_files and not json_files:
        print(f"No error logs found in: {log_dir}")
        return
    
    print(f"\n{'='*80}")
    print(f"ERROR LOGS - {log_dir}")
    print(f"{'='*80}\n")
    
    print(f"Found {len(txt_files)} error log(s):\n")
    
    for i, error_file in enumerate(txt_files, 1):
        mtime = error_file.stat().st_mtime
        mtime_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
        size = error_file.stat().st_size
        
        print(f"{i}. {error_file.name}")
        print(f"   Time: {mtime_str}")
        print(f"   Size: {size} bytes")
        print(f"   Path: {error_file}")
        print()


def view_error(log_dir: Path, filename: str) -> None:
    """View a specific error log."""
    error_file = log_dir / filename
    
    if not error_file.exists():
        print(f"Error log not found: {error_file}")
        return
    
    print(f"\n{'='*80}")
    print(f"VIEWING: {filename}")
    print(f"{'='*80}\n")
    
    with open(error_file, "r", encoding="utf-8") as f:
        content = f.read()
    
    print(content)


def view_latest(log_dir: Path) -> None:
    """View the most recent error log."""
    if not log_dir.exists():
        print(f"No error logs found. Directory doesn't exist: {log_dir}")
        return
    
    txt_files = sorted(log_dir.glob("error_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    
    if not txt_files:
        print(f"No error logs found in: {log_dir}")
        return
    
    latest = txt_files[0]
    view_error(log_dir, latest.name)


def export_errors(log_dir: Path, output_file: Path) -> None:
    """Export all error logs to a single file for sharing."""
    if not log_dir.exists():
        print(f"No error logs found. Directory doesn't exist: {log_dir}")
        return
    
    txt_files = sorted(log_dir.glob("error_*.txt"), key=lambda p: p.stat().st_mtime)
    
    if not txt_files:
        print(f"No error logs found in: {log_dir}")
        return
    
    with open(output_file, "w", encoding="utf-8") as out:
        out.write(f"COMBINED ERROR LOGS\n")
        out.write(f"{'='*80}\n")
        out.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        out.write(f"Total errors: {len(txt_files)}\n")
        out.write(f"{'='*80}\n\n")
        
        for i, error_file in enumerate(txt_files, 1):
            out.write(f"\n{'#'*80}\n")
            out.write(f"# ERROR {i}/{len(txt_files)}: {error_file.name}\n")
            out.write(f"{'#'*80}\n\n")
            
            with open(error_file, "r", encoding="utf-8") as f:
                out.write(f.read())
            
            out.write(f"\n\n")
    
    print(f"Exported {len(txt_files)} error log(s) to: {output_file}")
    print(f"File size: {output_file.stat().st_size} bytes")
    print(f"\nYou can now share this file when asking for help!")


def get_error_stats(log_dir: Path) -> None:
    """Get statistics about error logs."""
    if not log_dir.exists():
        print(f"No error logs found. Directory doesn't exist: {log_dir}")
        return
    
    json_files = list(log_dir.glob("error_*.json"))
    
    if not json_files:
        print(f"No error logs found in: {log_dir}")
        return
    
    error_types = {}
    sessions = set()
    
    for json_file in json_files:
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            error_type = data.get("error_type", "Unknown")
            session_id = data.get("session_id", "Unknown")
            
            error_types[error_type] = error_types.get(error_type, 0) + 1
            sessions.add(session_id)
        except Exception:
            pass
    
    print(f"\n{'='*80}")
    print(f"ERROR STATISTICS")
    print(f"{'='*80}\n")
    print(f"Total errors: {len(json_files)}")
    print(f"Sessions: {len(sessions)}")
    print(f"\nError types:")
    for error_type, count in sorted(error_types.items(), key=lambda x: x[1], reverse=True):
        print(f"  {error_type}: {count}")
    print()


def main():
    parser = argparse.ArgumentParser(description="View and manage error logs")
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path("error_logs"),
        help="Error log directory (default: error_logs)"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    
    # List command
    subparsers.add_parser("list", help="List all error logs")
    
    # View command
    view_parser = subparsers.add_parser("view", help="View a specific error log")
    view_parser.add_argument("filename", help="Error log filename to view")
    
    # Latest command
    subparsers.add_parser("latest", help="View the most recent error log")
    
    # Export command
    export_parser = subparsers.add_parser("export", help="Export all errors to a single file")
    export_parser.add_argument(
        "--output",
        type=Path,
        default=Path("all_errors.txt"),
        help="Output file (default: all_errors.txt)"
    )
    
    # Stats command
    subparsers.add_parser("stats", help="Show error statistics")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    if args.command == "list":
        list_errors(args.log_dir)
    elif args.command == "view":
        view_error(args.log_dir, args.filename)
    elif args.command == "latest":
        view_latest(args.log_dir)
    elif args.command == "export":
        export_errors(args.log_dir, args.output)
    elif args.command == "stats":
        get_error_stats(args.log_dir)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
