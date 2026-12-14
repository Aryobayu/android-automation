"""
Base adapter interface for device communication.
"""
from __future__ import annotations

import asyncio
import json
import shlex
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from shared.protocol import ExecutePayload, ResultPayload


class Adapter(ABC):
    """Base adapter for executing commands on the device."""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self._process_semaphore = asyncio.Semaphore(10)

    @abstractmethod
    async def execute(self, command: str, args: Dict[str, Any]) -> ResultPayload:
        """Execute a command and return result."""
        pass

    @abstractmethod
    async def execute_raw(self, cmd: str) -> ResultPayload:
        """Execute raw shell command."""
        pass

    async def execute_json(self, cmd: str) -> ResultPayload:
        """Execute command and parse JSON output."""
        result = await self.execute_raw(cmd)
        if result.success and result.data:
            try:
                result.data = json.loads(result.data)
            except json.JSONDecodeError:
                pass
        return result


class AdbShellAdapter(Adapter):
    """Execute commands via ADB shell."""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.serial = config.get("serial", "192.168.1.3:43197") if config else "192.168.1.3:43197"
        self.timeout = config.get("timeout", 30) if config else 30

    async def execute(self, command: str, args: Dict[str, Any]) -> ResultPayload:
        # Map command to shell command
        cmd_map = {
            "getprop": f"getprop {args.get('key', '')}",
            "settings_get": f"settings get {args.get('namespace', 'global')} {args.get('key', '')}",
            "settings_put": f"settings put {args.get('namespace', 'global')} {args.get('key', '')} {shlex.quote(str(args.get('value', '')))}",
            "pm_list": f"pm list packages {args.get('flags', '')}",
            "pm_uninstall": f"pm uninstall --user 0 {args.get('package', '')}",
            "am_start": f"am start -n {args.get('component', '')}",
            "am_force_stop": f"am force-stop {args.get('package', '')}",
            "dumpsys": f"dumpsys {args.get('service', '')} {args.get('args', '')}",
            "cmd": f"cmd {args.get('service', '')} {args.get('action', '')}",
            "screencap": f"screencap -p {args.get('path', '/sdcard/screen.png')}",
            "screenrecord": f"screenrecord {args.get('options', '')} {args.get('path', '/sdcard/record.mp4')}",
            "input_tap": f"input tap {args.get('x', 0)} {args.get('y', 0)}",
            "input_swipe": f"input swipe {args.get('x1', 0)} {args.get('y1', 0)} {args.get('x2', 0)} {args.get('y2', 0)} {args.get('duration', 100)}",
            "input_text": f"input text {shlex.quote(args.get('text', ''))}",
            "input_keyevent": f"input keyevent {args.get('keycode', 0)}",
            "cat": f"cat {args.get('path', '')}",
            "ls": f"ls -la {args.get('path', '')}",
            "stat": f"stat {args.get('path', '')}",
        }

        shell_cmd = cmd_map.get(command)
        if not shell_cmd:
            return ResultPayload(success=False, error=f"Unknown command: {command}")

        return await self.execute_raw(shell_cmd)

    async def execute_raw(self, cmd: str) -> ResultPayload:
        import time
        start = time.time()

        try:
            proc = await asyncio.create_subprocess_exec(
                "adb", "-s", self.serial, "shell", cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=self.timeout)
            exec_time = (time.time() - start) * 1000

            if proc.returncode == 0:
                return ResultPayload(
                    success=True,
                    data=stdout.decode().strip(),
                    execution_time_ms=exec_time
                )
            else:
                return ResultPayload(
                    success=False,
                    error=stderr.decode().strip(),
                    execution_time_ms=exec_time
                )
        except asyncio.TimeoutError:
            return ResultPayload(success=False, error="Command timeout", execution_time_ms=self.timeout * 1000)
        except Exception as e:
            return ResultPayload(success=False, error=str(e), execution_time_ms=(time.time() - start) * 1000)


class TermuxAdapter(Adapter):
    """Execute commands inside Termux environment."""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.serial = config.get("serial", "192.168.1.3:43197") if config else "192.168.1.3:43197"
        self.termux_prefix = config.get("termux_prefix", "/data/data/com.termux/files/usr") if config else "/data/data/com.termux/files/usr"
        self.timeout = config.get("timeout", 60) if config else 60

    def _termux_cmd(self, cmd: str) -> List[str]:
        return [
            "adb", "-s", self.serial, "shell",
            f"export PATH={self.termux_prefix}/bin:$PATH && {cmd}"
        ]

    async def execute(self, command: str, args: Dict[str, Any]) -> ResultPayload:
        cmd_map = {
            "python": f"python -c {shlex.quote(args.get('code', ''))}",
            "python_script": f"python {shlex.quote(args.get('path', ''))} {args.get('args', '')}",
            "node": f"node -e {shlex.quote(args.get('code', ''))}",
            "node_script": f"node {shlex.quote(args.get('path', ''))} {args.get('args', '')}",
            "pip": f"pip {args.get('args', '')}",
            "playwright": f"playwright {args.get('args', '')}",
            "curl": f"curl {args.get('args', '')}",
            "wget": f"wget {args.get('args', '')}",
            "git": f"git {args.get('args', '')}",
            "termux_api": f"termux-api {args.get('args', '')}",
        }

        shell_cmd = cmd_map.get(command)
        if not shell_cmd:
            return ResultPayload(success=False, error=f"Unknown Termux command: {command}")

        return await self.execute_raw(shell_cmd)

    async def execute_raw(self, cmd: str) -> ResultPayload:
        import time
        start = time.time()

        try:
            full_cmd = self._termux_cmd(cmd)
            proc = await asyncio.create_subprocess_exec(
                *full_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=self.timeout)
            exec_time = (time.time() - start) * 1000

            return ResultPayload(
                success=proc.returncode == 0,
                data=stdout.decode().strip() if stdout else None,
                error=stderr.decode().strip() if stderr and proc.returncode != 0 else None,
                execution_time_ms=exec_time
            )
        except asyncio.TimeoutError:
            return ResultPayload(success=False, error="Command timeout", execution_time_ms=self.timeout * 1000)
        except Exception as e:
            return ResultPayload(success=False, error=str(e), execution_time_ms=(time.time() - start) * 1000)


class ChromeCdpAdapter(Adapter):
    """Execute commands via Chrome DevTools Protocol."""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.host = config.get("host", "localhost") if config else "localhost"
        self.port = config.get("port", 9222) if config else 9222
        self._ws = None
        self._msg_id = 0
        self._pending: Dict[int, asyncio.Future] = {}

    async def connect(self) -> bool:
        import websockets
        try:
            # Get browser websocket URL
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"http://{self.host}:{self.port}/json/version")
                data = resp.json()
                ws_url = data["webSocketDebuggerUrl"]

            self._ws = await websockets.connect(ws_url)
            asyncio.create_task(self._receive_loop())
            return True
        except Exception as e:
            print(f"CDP connection failed: {e}")
            return False

    async def _receive_loop(self):
        import websockets
        try:
            async for message in self._ws:
                data = json.loads(message)
                if "id" in data and data["id"] in self._pending:
                    future = self._pending.pop(data["id"])
                    future.set_result(data)
        except websockets.ConnectionClosed:
            pass

    async def _send_cdp(self, method: str, params: Dict = None) -> Dict:
        if not self._ws:
            await self.connect()
        if not self._ws:
            raise RuntimeError("CDP not connected")

        self._msg_id += 1
        msg = {"id": self._msg_id, "method": method, "params": params or {}}
        future = asyncio.get_event_loop().create_future()
        self._pending[self._msg_id] = future

        await self._ws.send(json.dumps(msg))
        return await asyncio.wait_for(future, timeout=30)

    async def execute(self, command: str, args: Dict[str, Any]) -> ResultPayload:
        import time
        start = time.time()

        cmd_map = {
            "get_targets": ("Target.getTargets", {}),
            "create_target": ("Target.createTarget", {"url": args.get("url", "about:blank")}),
            "close_target": ("Target.closeTarget", {"targetId": args.get("target_id")}),
            "attach": ("Target.attachToTarget", {"targetId": args.get("target_id"), "flatten": True}),
            "navigate": ("Page.navigate", {"url": args.get("url")}),
            "reload": ("Page.reload", {"ignoreCache": args.get("ignore_cache", False)}),
            "evaluate": ("Runtime.evaluate", {
                "expression": args.get("expression", ""),
                "awaitPromise": args.get("await_promise", True),
                "returnByValue": args.get("return_by_value", True)
            }),
            "screenshot": ("Page.captureScreenshot", {
                "format": args.get("format", "png"),
                "quality": args.get("quality", 80)
            }),
            "get_dom": ("DOM.getDocument", {"depth": args.get("depth", -1), "pierce": True}),
            "query_selector": ("DOM.querySelector", {
                "nodeId": args.get("node_id"),
                "selector": args.get("selector")
            }),
            "get_attributes": ("DOM.getAttributes", {"nodeId": args.get("node_id")}),
            "click": ("Input.dispatchMouseEvent", {
                "type": "mousePressed",
                "x": args.get("x"),
                "y": args.get("y"),
                "button": "left",
                "clickCount": 1
            }),
            "type": ("Input.insertText", {"text": args.get("text", "")}),
            "enable_network": ("Network.enable", {}),
            "enable_runtime": ("Runtime.enable", {}),
            "enable_page": ("Page.enable", {}),
        }

        cdp_method, cdp_params = cmd_map.get(command, (None, None))
        if not cdp_method:
            return ResultPayload(success=False, error=f"Unknown CDP command: {command}")

        try:
            result = await self._send_cdp(cdp_method, cdp_params)
            exec_time = (time.time() - start) * 1000

            if "error" in result:
                return ResultPayload(success=False, error=result["error"].get("message", "CDP error"), execution_time_ms=exec_time)

            return ResultPayload(success=True, data=result.get("result"), execution_time_ms=exec_time)
        except Exception as e:
            return ResultPayload(success=False, error=str(e), execution_time_ms=(time.time() - start) * 1000)

    async def execute_raw(self, cmd: str) -> ResultPayload:
        return ResultPayload(success=False, error="Raw commands not supported for CDP adapter")

    async def close(self):
        if self._ws:
            await self._ws.close()