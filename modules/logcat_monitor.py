"""
Background Logcat Monitor: monitors adb logcat for target package during test sessions.
Captures Fatal Exceptions, ANRs, and critical errors for Verifier payload and HTML reports.
"""
from __future__ import annotations

import asyncio
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional
from modules.adb_client import AdbClient


@dataclass
class LogcatEntry:
    """Single logcat entry with parsed fields."""
    timestamp: float
    pid: int
    tid: int
    level: str
    tag: str
    message: str
    raw: str


@dataclass
class LogcatAnomaly:
    """Detected anomaly in logcat."""
    anomaly_type: str  # "CRASH", "ANR", "EXCEPTION", "ERROR"
    timestamp: float
    pid: int
    tag: str
    message: str
    raw_line: str


class LogcatMonitor:
    """
    Background logcat monitor for a specific package.
    Runs in background thread, captures filtered log entries.
    """
    
    # Patterns for anomaly detection
    CRASH_PATTERNS = [
        r"FATAL EXCEPTION",
        r"AndroidRuntime.*FATAL",
        r"Exception.*:",
        r"Error.*:",
    ]
    
    ANR_PATTERNS = [
        r"ANR in ",
        r"Application Not Responding",
    ]
    
    def __init__(self, adb_client: AdbClient, package: str, buffer_size: int = 10000):
        self.adb = adb_client
        self.package = package
        self.buffer_size = buffer_size
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        self._buffer: deque = deque(maxlen=10000)
        self._anomalies: list = []
        self._lock = threading.Lock()
        
        # Compile regex patterns
        self._crash_patterns = [re.compile(p, re.IGNORECASE) for p in self.CRASH_PATTERNS]
        self._anr_patterns = [re.compile(p, re.IGNORECASE) for p in self.ANR_PATTERNS]
        
        # Filter for target package
        self._package_filter = re.compile(rf"{re.escape(package)}", re.IGNORECASE)
        
        self._start_time: float = 0
        self._process: Optional[subprocess.Popen] = None
    
    def start(self) -> None:
        """Start background logcat monitoring."""
        if self._running:
            return
        
        self._running = True
        self._stop_event.clear()
        self._start_time = time.time()
        self._anomalies.clear()
        self._buffer.clear()
        
        # Clear logcat buffer first
        try:
            self.adb.shell("logcat -c")
        except Exception:
            pass
        
        # Start background thread
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        
        # Give it a moment to start
        time.sleep(0.5)
    
    def stop(self) -> dict:
        """Stop monitoring and return captured anomalies."""
        if not self._running:
            return {"anomalies": [], "duration": 0, "total_lines": 0}
        
        self._running = False
        self._stop_event.set()
        
        if self._thread:
            self._thread.join(timeout=5)
        
        duration = time.time() - self._start_time
        
        with self._lock:
            anomalies = list(self._anomalies)
            total_lines = len(self._buffer)
        
        return {
            "anomalies": anomalies,
            "duration": time.time() - self._start_time,
            "total_lines": len(self._buffer),
            "anomaly_count": len(self._anomalies),
        }
    
    def _monitor_loop(self):
        """Background thread: continuously read logcat."""
        cmd = [
            "adb", "-s", self.adb.serial, "logcat",
            "-T", "1",  # Only new lines since start
            "-v", "threadtime",  # Format with timestamp, pid, tid, level, tag
            f"*:{self.package}:V"  # Filter to package + verbose
        ]
        
        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            
            while self._running and not self._stop_event.is_set():
                line = self._process.stdout.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                
                line = line.strip()
                if not line:
                    continue
                
                # Parse log line
                entry = self._parse_line(line)
                if entry:
                    with self._lock:
                        self._buffer.append(entry)
                    
                    # Check for anomalies
                    anomaly = self._detect_anomaly(entry)
                    if anomaly:
                        with self._lock:
                            self._anomalies.append(anomaly)
                        
        except Exception as e:
            # Log error but don't crash the monitor
            pass
        finally:
            if self._process:
                self._process.terminate()
    
    def _parse_line(self, line: str) -> Optional[LogcatEntry]:
        """Parse logcat line in threadtime format."""
        # Format: MM-DD HH:MM:SS.mmm PID TID LEVEL TAG: MESSAGE
        pattern = r'^(\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})\s+(\d+)\s+(\d+)\s+(\w)\s+(.+?):\s*(.*)$'
        match = re.match(pattern, line)
        if not match:
            return None
        
        timestamp_str, pid_str, tid_str, level, tag, message = match.groups()
        
        # Parse timestamp
        try:
            dt = datetime.strptime(timestamp_str, "%m-%d %H:%M:%S.%f")
            timestamp = time.mktime(datetime.now().replace(
                month=int(timestamp_str[:2]),
                day=int(timestamp_str[3:5]),
                hour=int(timestamp_str[6:8]),
                minute=int(timestamp_str[9:11]),
                second=int(timestamp_str[12:14]),
                microsecond=int(timestamp_str[15:18]) * 1000
            ).timetuple())
        except:
            timestamp = time.time()
        
        # Filter by package
        if self._package_filter and self._package_filter.search(f"{tag} {message}") is None:
            return None
        
        return LogcatEntry(
            timestamp=timestamp,
            pid=int(pid_str),
            tid=int(tid_str),
            level=level,
            tag=tag,
            message=message,
            raw=line,
        )
    
    def _detect_anomaly(self, entry: LogcatEntry) -> Optional[LogcatAnomaly]:
        """Detect if log entry contains crash/ANR/anomaly."""
        text = f"{entry.tag} {entry.message}"
        
        # Check for crash patterns
        for pattern in self._crash_patterns:
            if pattern.search(text):
                return LogcatAnomaly(
                    anomaly_type="CRASH",
                    timestamp=entry.timestamp,
                    pid=entry.pid,
                    tag=entry.tag,
                    message=entry.message,
                    raw_line=entry.raw,
                )
        
        # Check for ANR patterns
        for pattern in self._anr_patterns:
            if pattern.search(text):
                return LogcatAnomaly(
                    anomaly_type="ANR",
                    timestamp=entry.timestamp,
                    pid=entry.pid,
                    tag=entry.tag,
                    message=entry.message,
                    raw_line=entry.raw,
                )
        
        return None
    
    def get_anomalies(self) -> list:
        """Get all captured anomalies."""
        with self._lock:
            return list(self._anomalies)
    
    def get_recent_logs(self, limit: int = 100) -> list:
        """Get recent log entries."""
        with self._lock:
            return list(self._buffer)[-limit:]
    
    def get_summary(self) -> dict:
        """Get monitoring summary."""
        with self._lock:
            return {
                "total_lines": len(self._buffer),
                "anomaly_count": len(self._anomalies),
                "crash_count": sum(1 for a in self._anomalies if a.anomaly_type == "CRASH"),
                "anr_count": sum(1 for a in self._anomalies if a.anomaly_type == "ANR"),
                "duration": time.time() - self._start_time,
                "recent_anomalies": [
                    {
                        "type": a.anomaly_type,
                        "timestamp": a.timestamp,
                        "tag": a.tag,
                        "message": a.message[:200],
                    }
                    for a in self._anomalies[-10:]
                ],
            }


class SimpleLogcatMonitor:
    """
    Simpler synchronous version for non-async contexts.
    Runs logcat capture in a blocking manner with timeout.
    """
    
    def __init__(self, adb_client, package: str, max_lines: int = 10000):
        self.adb = adb_client
        self.package = package
        self.max_lines = max_lines
        self._buffer: list = []
        self._anomalies: list = []
        
        self._crash_patterns = [
            re.compile(r"FATAL EXCEPTION", re.IGNORECASE),
            re.compile(r"AndroidRuntime.*FATAL", re.IGNORECASE),
            re.compile(r"Exception.*:", re.IGNORECASE),
            re.compile(r"Error.*:", re.IGNORECASE),
        ]
        self._anr_patterns = [
            re.compile(r"ANR in ", re.IGNORECASE),
            re.compile(r"Application Not Responding", re.IGNORECASE),
        ]
        self._package_filter = re.compile(re.escape(package), re.IGNORECASE)
    
    def capture(self, timeout: int = 10) -> dict:
        """Capture logcat for specified timeout seconds."""
        self._anomalies = []
        self._buffer = []
        
        # Clear logcat buffer first
        self.adb.shell("logcat -c")
        
        # Start capturing
        cmd = [
            "adb", "-s", self.adb.serial, "logcat",
            "-T", "1",  # Only new lines since start
            "-v", "threadtime",
            f"*:V"
        ]
        
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        
        start_time = time.time()
        line_count = 0
        
        try:
            while time.time() - start_time < timeout:
                line = proc.stdout.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                
                line = line.strip()
                if not line:
                    continue
                
                line_count += 1
                
                # Parse and check for anomalies
                entry = self._parse_line(line)
                if entry:
                    anomaly = self._detect_anomaly(entry)
                    if anomaly:
                        self._anomalies.append(anomaly)
                        
        except subprocess.TimeoutExpired:
            pass
        except Exception as e:
            pass
        finally:
            proc.terminate()
            proc.wait(timeout=2)
        
        return {
            "anomalies": [
                {
                    "type": a.anomaly_type,
                    "timestamp": a.timestamp,
                    "pid": a.pid,
                    "tag": a.tag,
                    "message": a.message[:500],
                    "raw": a.raw_line,
                }
                for a in self._anomalies
            ],
            "total_lines": line_count,
            "duration": time.time() - start_time,
        }
    
    def _parse_line(self, line: str) -> Optional[dict]:
        """Parse logcat line in threadtime format."""
        pattern = r'^(\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})\s+(\d+)\s+(\d+)\s+(\w)\s+(.+?):\s*(.*)$'
        match = re.match(pattern, line)
        if not match:
            return None
        
        timestamp_str, pid_str, tid_str, level, tag, message = match.groups()
        
        # Filter by package
        if self._package_filter and self._package_filter.search(f"{tag} {message}") is None:
            return None
        
        return {
            "timestamp": timestamp_str,
            "pid": int(pid_str),
            "tid": int(tid_str),
            "level": level,
            "tag": tag,
            "message": message,
            "raw": line,
        }
    
    def _detect_anomaly(self, entry: dict) -> Optional[dict]:
        text = f"{entry['tag']} {entry['message']}"
        
        for pattern in [re.compile(p, re.IGNORECASE) for p in [
            "FATAL EXCEPTION", "AndroidRuntime.*FATAL", "Exception.*:", "Error.*:"
        ]]:
            if pattern.search(text):
                return {
                    "type": "CRASH",
                    "pid": entry["pid"],
                    "tag": entry["tag"],
                    "message": entry["message"][:500],
                }
        
        for pattern in [re.compile(r"ANR in ", re.IGNORECASE), re.compile(r"Application Not Responding", re.IGNORECASE)]:
            if pattern.search(text):
                return {
                    "type": "ANR",
                    "pid": entry["pid"],
                    "tag": entry["tag"],
                    "message": entry["message"][:500],
                }
        
        return None


# Convenience function for quick logcat capture
def capture_logcat(adb_client, package: str, timeout: int = 10) -> dict:
    """Quick logcat capture with anomaly detection."""
    monitor = SimpleLogcatMonitor(adb_client, package)
    return monitor.capture(timeout)


def capture_logcat_for_verifier(adb_client, package: str, duration: int = 10) -> dict:
    """
    Capture logcat for Verifier payload.
    Returns structured data for AI Judge.
    """
    return capture_logcat(adb_client, package, timeout=duration)


# For backward compatibility
def capture_logcat(adb_client, package: str, timeout: int = 10) -> dict:
    """Capture logcat with anomaly detection."""
    monitor = SimpleLogcatMonitor(adb_client, package)
    return monitor.capture(timeout)
