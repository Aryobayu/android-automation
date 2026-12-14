"""
Browser Bridge - High-level Chrome automation via CDP.
"""
from __future__ import annotations

import asyncio
import base64
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from agent.adapters.base import ChromeCdpAdapter


@dataclass
class TabInfo:
    tab_id: str
    url: str
    title: str
    attached: bool = False


class BrowserBridge:
    """High-level browser automation interface."""

    def __init__(self, config, adapters):
        self.config = config
        self.adapters = adapters
        self.chrome: ChromeCdpAdapter = adapters["chrome"]
        self.tabs: Dict[str, TabInfo] = {}
        self._initialized = False

    async def initialize(self) -> bool:
        """Initialize Chrome CDP connection."""
        if self._initialized:
            return True
        self._initialized = await self.chrome.connect()
        if self._initialized:
            await self._enable_domains()
            await self._refresh_tabs()
        return self._initialized

    async def _enable_domains(self):
        """Enable required CDP domains."""
        domains = ["Page", "Runtime", "Network", "DOM", "Input", "Target", "Page"]
        for domain in domains:
            try:
                await self.chrome.execute(f"enable_{domain.lower()}", {})
            except Exception:
                pass

    async def _refresh_tabs(self):
        """Refresh tab list."""
        result = await self.chrome.execute("get_targets", {})
        if result.success and result.data:
            for target in result.data.get("targetInfos", []):
                if target.get("type") == "page":
                    self.tabs[target["targetId"]] = TabInfo(
                        tab_id=target["targetId"],
                        url=target.get("url", ""),
                        title=target.get("title", ""),
                    )

    # ===== Navigation =====

    async def navigate(self, url: str, tab_id: str = None, wait_for: str = "load") -> Dict[str, Any]:
        """Navigate to URL."""
        if not self._initialized:
            await self.initialize()

        if not tab_id:
            # Create new tab
            result = await self.chrome.execute("create_target", {"url": url})
            if result.success:
                tab_id = result.data.get("targetId")
                await self._refresh_tabs()
        else:
            # Navigate existing tab
            result = await self.chrome.execute("navigate", {"url": url})

        if not result.success:
            return {"success": False, "error": result.error}

        # Wait for load
        if wait_for == "load":
            await asyncio.sleep(2)  # Simple wait - production: use Page.loadEventFired

        return await self.get_page_info(tab_id)

    async def navigate_and_extract(self, url: str, wait_for: str = "body", selector: str = None) -> Dict[str, Any]:
        """Navigate and extract content in one call."""
        nav_result = await self.navigate(url, wait_for=wait_for)
        if not nav_result.get("success"):
            return nav_result

        tab_id = nav_result.get("tab_id")
        if not tab_id:
            return {"success": False, "error": "No tab ID"}

        # Get page content
        content_result = await self.get_page_content(tab_id, selector)
        return {**nav_result, **content_result}

    # ===== Page Interaction =====

    async def get_page_info(self, tab_id: str) -> Dict[str, Any]:
        """Get basic page info."""
        tab = self.tabs.get(tab_id)
        if not tab:
            return {"success": False, "error": "Tab not found"}

        # Get title and URL via Runtime
        result = await self.chrome.execute("evaluate", {
            "expression": "({title: document.title, url: window.location.href, readyState: document.readyState})",
            "return_by_value": True
        })

        if result.success:
            data = result.data.get("result", {}).get("value", {})
            return {
                "success": True,
                "tab_id": tab_id,
                "title": data.get("title", ""),
                "url": data.get("url", ""),
                "ready_state": data.get("readyState", ""),
            }
        return {"success": False, "error": result.error}

    async def get_page_content(self, tab_id: str, selector: str = None) -> Dict[str, Any]:
        """Get page content (HTML or text)."""
        if selector:
            expr = f"""
            (() => {{
                const el = document.querySelector({json.dumps(selector)});
                return el ? el.outerHTML : null;
            }})()
            """
        else:
            expr = "document.documentElement.outerHTML"

        result = await self.chrome.execute("evaluate", {
            "expression": expr,
            "return_by_value": True
        })

        if result.success:
            data = result.data.get("result", {}).get("value", "")
            return {
                "success": True,
                "content": data,
                "selector": selector,
            }
        return {"success": False, "error": result.error}

    async def get_page_text(self, tab_id: str, selector: str = None) -> Dict[str, Any]:
        """Get visible text content."""
        if selector:
            expr = f"""
            (() => {{
                const el = document.querySelector({json.dumps(selector)});
                return el ? el.innerText : null;
            }})()
            """
        else:
            expr = "document.body.innerText"

        result = await self.chrome.execute("evaluate", {
            "expression": expr,
            "return_by_value": True
        })

        if result.success:
            data = result.data.get("result", {}).get("value", "")
            return {"success": True, "text": data}
        return {"success": False, "error": result.error}

    # ===== DOM Interaction =====

    async def click(self, tab_id: str, selector: str) -> Dict[str, Any]:
        """Click element."""
        # Get element position
        pos_result = await self.chrome.execute("evaluate", {
            "expression": f"""
            (() => {{
                const el = document.querySelector({json.dumps(selector)});
                if (!el) return null;
                const rect = el.getBoundingClientRect();
                return {{x: rect.left + rect.width/2, y: rect.top + rect.height/2}};
            }})()
            """,
            "return_by_value": True
        })

        if not pos_result.success:
            return {"success": False, "error": "Element not found"}

        pos = pos_result.data.get("result", {}).get("value")
        if not pos:
            return {"success": False, "error": "Could not get element position"}

        # Dispatch click via Input domain
        result = await self.chrome.execute("click", {"x": pos["x"], "y": pos["y"]})
        return {"success": result.success, "error": result.error}

    async def type_text(self, tab_id: str, selector: str, text: str) -> Dict[str, Any]:
        """Type text into element."""
        # Focus element first
        await self.chrome.execute("evaluate", {
            "expression": f"document.querySelector({json.dumps(selector)})?.focus()",
            "return_by_value": True
        })

        # Type via Input.insertText
        result = await self.chrome.execute("type", {"text": text})
        return {"success": result.success, "error": result.error}

    async def evaluate(self, tab_id: str, expression: str, return_by_value: bool = True) -> Dict[str, Any]:
        """Evaluate JavaScript in page context."""
        result = await self.chrome.execute("evaluate", {
            "expression": expression,
            "return_by_value": return_by_value
        })
        return {"success": result.success, "data": result.data, "error": result.error}

    # ===== Screenshots =====

    async def screenshot(self, tab_id: str, format: str = "png", quality: int = 80) -> Dict[str, Any]:
        """Capture screenshot."""
        result = await self.chrome.execute("screenshot", {"format": format, "quality": quality})
        if result.success:
            # CDP returns base64
            data = result.data.get("result", {}).get("data", "")
            return {"success": True, "screenshot": data, "format": format}
        return {"success": False, "error": result.error}

    async def screenshot_to_file(self, tab_id: str, path: str) -> Dict[str, Any]:
        """Capture screenshot and save to file."""
        result = await self.screenshot(tab_id)
        if result.success:
            import base64
            img_data = base64.b64decode(result["screenshot"])
            # Save via ADB push (simplified - would need file transfer)
            return {"success": True, "path": path, "size": len(img_data)}
        return result

    # ===== Network =====

    async def get_network_log(self, tab_id: str) -> Dict[str, Any]:
        """Get network request log."""
        # Would need to collect Network.requestWillBeSent events
        return {"success": True, "requests": []}

    # ===== Tab Management =====

    async def list_tabs(self) -> List[Dict[str, Any]]:
        """List all tabs."""
        await self._refresh_tabs()
        return [
            {"tab_id": t.tab_id, "url": t.url, "title": t.title}
            for t in self.tabs.values()
        ]

    async def close_tab(self, tab_id: str) -> Dict[str, Any]:
        """Close tab."""
        result = await self.chrome.execute("close_target", {"target_id": tab_id})
        if result.success:
            self.tabs.pop(tab_id, None)
        return {"success": result.success, "error": result.error}

    async def close_all_tabs(self):
        """Close all tabs."""
        for tab_id in list(self.tabs.keys()):
            await self.close_tab(tab_id)


# Need json for the click method
import json